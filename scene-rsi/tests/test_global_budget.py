"""Synthetic sessions only; this test does not run models."""
import json
import importlib.util
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'harness'))
from global_budget import GlobalBudget,BudgetExceeded
import run_rsi


class GlobalBudgetTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.file=self.root/'budget.json';self.budget=GlobalBudget(self.file)

    def session(self,name,requests,usage):
        path=self.root/name;(path/'bridge').mkdir(parents=True)
        (path/'bridge/model_requests.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in requests))
        (path/'bridge/token_usage.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in usage))
        return path

    def test_development_limits_reserve_validation_and_migration(self):
        self.budget.reserve(self.root/'u','U','development',350)
        self.budget.reserve(self.root/'h','H','development',350)
        with self.assertRaises(BudgetExceeded):self.budget.reserve(self.root/'b','B','development',1)
        with self.assertRaises(ValueError):self.budget.advance_to_validation()
        self.budget.finish(self.root/'u','failed','fixture')
        self.budget.finish(self.root/'h','interrupted','fixture')
        # Missing request logs retain slots and unknown usage, not fictitious zeros.
        self.assertEqual(self.budget.observe()['occupied_call_slots'],700)
        self.assertTrue(self.budget.observe()['usage_is_lower_bound'])
        self.budget.advance_to_validation()
        with self.assertRaises(ValueError):self.budget.reserve(self.root/'late','U','development',1)
        self.budget.reserve(self.root/'migration','B','migration',300)
        with self.assertRaises(BudgetExceeded):self.budget.reserve(self.root/'extra','H','migration',1)

    def test_finished_log_releases_only_unused_slots_and_counts_usage(self):
        session=self.session('u',[{'request_id':'a'},{'request_id':'b'}],
            [{'request_id':'a','usage':{'input_tokens':100,'output_tokens':20,'cached_input_tokens':50,'reasoning_output_tokens':10}}])
        self.budget.reserve(session,'U','development',10)
        self.assertEqual(self.budget.observe()['occupied_call_slots'],10)
        observed=self.budget.finish(session,'failed','synthetic interruption')
        self.assertEqual((observed['calls'],observed['occupied_call_slots'],observed['reported_tokens']),(2,2,120))
        self.assertEqual(observed['requests_without_usage'],1)
        self.assertTrue(observed['usage_is_lower_bound'])
        self.assertEqual(observed['sessions'][0]['status'],'failed')

    def test_reported_token_stop_and_phase_transition(self):
        self.budget.register_external('probe','preflight','preflight',1,8400000,0,'probe.jsonl','completed')
        with self.assertRaises(BudgetExceeded):self.budget.check()
        with self.assertRaises(BudgetExceeded):self.budget.reserve(self.root/'u','U','development',1)
        self.budget.advance_to_validation()
        self.budget.reserve(self.root/'u','U','migration',1)
        self.assertEqual(self.budget.observe()['active_limits'],{'calls':1000,'tokens':12000000})

    def test_external_unknown_retries_reserve_slots_without_inventing_usage(self):
        self.budget.register_external('sol','preflight','preflight',1,14234,0,'sol.jsonl','completed',possible_additional_attempts=4)
        self.budget.register_external('astra','preflight','preflight',1,None,1,'astra.jsonl','failed')
        observed=self.budget.observe()
        self.assertEqual((observed['calls'],observed['occupied_call_slots'],observed['reported_tokens']),(2,6,14234))
        self.assertEqual(observed['possible_additional_attempts'],4)
        self.assertEqual(observed['requests_without_usage'],1)
        self.assertTrue(observed['usage_is_lower_bound'])

    def test_register_completed_preflight_uses_real_saved_log_and_rejects_duplicate(self):
        session=self.session('preflight',[{'request_id':'a'}],[{'request_id':'a','usage':{'input_tokens':9,'output_tokens':3}}])
        observed=self.budget.register_finished_session(session,'preflight','preflight','completed')
        self.assertEqual((observed['calls'],observed['reported_tokens'],observed['occupied_call_slots']),(1,12,1))
        with self.assertRaises(ValueError):self.budget.register_finished_session(session,'preflight','preflight','completed')

    def test_truncated_request_log_keeps_reserved_slots_and_unknown_status(self):
        session=self.session('truncated',[{'request_id':'a'}],[])
        self.budget.reserve(session,'U','development',5)
        with (session/'bridge/model_requests.jsonl').open('a') as output:output.write('{"request_id":')
        observed=self.budget.finish(session,'interrupted')
        self.assertEqual(observed['calls'],1)
        self.assertEqual(observed['occupied_call_slots'],5)
        self.assertEqual(observed['completed_sessions_without_complete_request_log'],1)
        self.assertTrue(observed['usage_is_lower_bound'])

    def test_last_reserved_request_may_finish_at_exact_call_cap(self):
        small=GlobalBudget(self.root/'small.json',calls=10,tokens=1000,reserved_calls=3,reserved_tokens=300)
        session=self.session('last',[{'request_id':str(i)} for i in range(7)],[])
        small.reserve(session,'U','development',7)
        self.assertEqual(small.check()['calls'],7)
        with self.assertRaises(BudgetExceeded):small.reserve(self.root/'extra','H','development',1)

    def test_concurrent_reservations_cannot_oversubscribe(self):
        script=('import sys;sys.path.insert(0,sys.argv[1]);from global_budget import GlobalBudget,BudgetExceeded;'
                'b=GlobalBudget(sys.argv[2]);'
                'exec("try:\\n b.reserve(sys.argv[3],sys.argv[4],\\\"development\\\",400)\\n print(\\\"reserved\\\")\\nexcept BudgetExceeded:\\n print(\\\"rejected\\\")")')
        processes=[subprocess.Popen([sys.executable,'-c',script,str(ROOT/'harness'),str(self.file),str(self.root/name),name],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for name in ['U','H']]
        results=[p.communicate(timeout=5) for p in processes]
        self.assertTrue(all(p.returncode==0 for p in processes),results)
        self.assertEqual(sorted(out.strip() for out,_ in results),['rejected','reserved'])
        self.assertEqual(self.budget.observe()['occupied_call_slots'],400)

    def test_both_sdk_supervisors_register_failure_only_when_enabled(self):
        for source in [ROOT/'harness/run_sdk_session.py',ROOT/'human_aligned_evaluator/runtime_source/harness/run_sdk_session.py']:
            label='main' if source.parent.parent==ROOT else 'evaluator'
            spec=importlib.util.spec_from_file_location('supervisor_'+label,source)
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            directory=self.root/label;directory.mkdir()
            home=self.root/('home-'+label);(home/'.codex').mkdir(parents=True)
            (home/'.codex/auth.json').write_text('{}')
            original=signal.getsignal(signal.SIGTERM)
            try:
                with patch.object(module,'prepare',return_value=directory),patch.object(Path,'home',return_value=home),\
                     patch.object(module.socket,'socket') as sock,patch('builtins.print'),\
                     patch.dict(os.environ,{'SCENE_RSI_GLOBAL_BUDGET':str(self.file),'SCENE_RSI_BUDGET_CONDITION':'H'},clear=False):
                    sock.return_value.__enter__.return_value.connect_ex.return_value=0
                    with self.assertRaises(RuntimeError):module.execute(directory,None,'fixture',calls=3,session={})
            finally:signal.signal(signal.SIGTERM,original)
            row=next(x for x in self.budget.observe()['sessions'] if x['source']==str(directory))
            self.assertEqual((row['condition'],row['status'],row['occupied_call_slots']),('H','failed',3))

        before=self.budget.observe()['occupied_call_slots']
        directory=self.root/'disabled';directory.mkdir();home=self.root/'home-disabled';(home/'.codex').mkdir(parents=True)
        (home/'.codex/auth.json').write_text('{}')
        original=signal.getsignal(signal.SIGTERM)
        try:
            with patch.object(module,'prepare',return_value=directory),patch.object(Path,'home',return_value=home),\
                 patch.object(module.socket,'socket') as sock,patch('builtins.print'),\
                 patch.dict(os.environ,{},clear=False):
                os.environ.pop('SCENE_RSI_GLOBAL_BUDGET',None)
                sock.return_value.__enter__.return_value.connect_ex.return_value=0
                with self.assertRaises(RuntimeError):module.execute(directory,None,'fixture',calls=3,session={})
        finally:signal.signal(signal.SIGTERM,original)
        self.assertEqual(self.budget.observe()['occupied_call_slots'],before)

    def test_supervisor_checks_shared_limit_during_startup_and_records_failure(self):
        spec=importlib.util.spec_from_file_location('budget_supervisor',ROOT/'harness/run_sdk_session.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        directory=self.root/'monitored';directory.mkdir();home=self.root/'monitored-home';(home/'.codex').mkdir(parents=True)
        (home/'.codex/auth.json').write_text('{}')
        class Process:
            pid=12345
            def poll(self):return None
            def wait(self,timeout=None):return 0
        original=signal.getsignal(signal.SIGTERM)
        try:
            with patch.object(module,'prepare',return_value=directory),patch.object(Path,'home',return_value=home),\
                 patch.object(module.socket,'socket') as sock,patch.object(module.subprocess,'Popen',return_value=Process()),\
                 patch.object(module.os,'killpg'),patch.object(GlobalBudget,'check',side_effect=BudgetExceeded('fixture limit')) as check,\
                 patch('builtins.print'),patch.dict(os.environ,{'SCENE_RSI_GLOBAL_BUDGET':str(self.file)},clear=False):
                sock.return_value.__enter__.return_value.connect_ex.return_value=1
                with self.assertRaises(BudgetExceeded):module.execute(directory,None,'fixture',calls=3,session={})
        finally:signal.signal(signal.SIGTERM,original)
        check.assert_called()
        row=self.budget.observe()['sessions'][0]
        self.assertEqual((row['status'],row['occupied_call_slots']),('failed',3))

    def controller(self):
        controller=run_rsi.Controller.__new__(run_rsi.Controller)
        controller.directory=self.root/'controller';controller.directory.mkdir()
        controller.config={'budgets':{'student':{'calls':4,'seconds':10},'total':{
            'wall_seconds':1000,'model_calls':1000,'reported_tokens':12000000,'child_cpu_seconds':1000}}}
        controller.record={};controller.allocated_calls=0;controller.save=lambda:None
        controller.observe=lambda:{'wall_seconds':0,'model_calls':0,'reported_tokens':0,'observed_child_cpu_seconds':0}
        return controller

    def test_controller_converts_shared_limit_to_batch_stop_not_task_failure(self):
        self.budget.register_external('probe','preflight','preflight',1,8400000,0,'fixture','completed')
        controller=self.controller();job={'status':'prepared','job_id':'R1','student_run':'unused','errors':[]}
        with patch.dict(os.environ,{'SCENE_RSI_GLOBAL_BUDGET':str(self.file)},clear=False),\
             patch.object(controller,'evaluate_job') as evaluation:
            with self.assertRaises(run_rsi.BudgetStop):controller.finish_job(job)
        evaluation.assert_not_called()
        self.assertEqual(job['errors'],[])

    def test_controller_does_not_dispatch_when_reservation_cannot_fit(self):
        small_file=self.root/'small.json';small=GlobalBudget(small_file,calls=10,tokens=1000,reserved_calls=3,reserved_tokens=300)
        small.reserve(self.root/'active','H','development',5)
        controller=self.controller()
        with patch.dict(os.environ,{'SCENE_RSI_GLOBAL_BUDGET':str(small_file)},clear=False),\
             patch.object(run_rsi.validation,'dispatch') as dispatch:
            with self.assertRaises(run_rsi.BudgetStop):controller.launch('student',['fixture'],calls=3)
        dispatch.assert_not_called()

    def test_race_loser_turns_subprocess_failure_into_shared_batch_stop(self):
        small_file=self.root/'small.json';small=GlobalBudget(small_file,calls=10,tokens=1000,reserved_calls=3,reserved_tokens=300)
        controller=self.controller()
        def race(*args,**kwargs):
            small.reserve(self.root/'other','H','development',4)
            try:small.reserve(self.root/'loser','U','development',4)
            except BudgetExceeded:raise subprocess.CalledProcessError(1,['fixture'])
        with patch.dict(os.environ,{'SCENE_RSI_GLOBAL_BUDGET':str(small_file)},clear=False),\
             patch.object(run_rsi.validation,'dispatch',side_effect=race):
            with self.assertRaises(run_rsi.BudgetStop):controller.launch('student',['fixture'],calls=4)
        with self.assertRaises(BudgetExceeded):small.check()
        ledger=json.loads(small_file.read_text())
        self.assertEqual(ledger['events'][-1]['event'],'reservation_denied')


if __name__=='__main__':unittest.main()
