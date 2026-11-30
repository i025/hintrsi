"""Synthetic files only: no research/model calls or held-out task access."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'analysis'),str(ROOT/'harness')]
from global_budget import GlobalBudget
import pilot_report


class PilotReportTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.protocol=self.root/'protocol';self.protocol.mkdir()
        self.studies={c:self.root/'studies'/c for c in ('B','U','H')}
        for path in self.studies.values():
            path.mkdir(parents=True);pilot_report.save(path/'study.json',{'status':'prepared','rounds':[]})
        self.heldout=self.root/'heldout/T1.png';self.heldout.parent.mkdir();self.heldout.write_bytes(b'synthetic heldout')
        self.state=self.protocol/'state.json';pilot_report.save(self.state,{'status':'prepared','completed':[]})
        self.budget=self.root/'budget.json';GlobalBudget(self.budget)
        self.plan=self.protocol/'plan.json';pilot_report.save(self.plan,{'state_file':str(self.state),'global_budget':str(self.budget),
            'studies':{k:str(v) for k,v in self.studies.items()},'migration_tasks':[{'id':'T1','reference_image':str(self.heldout)}]})

    def write_run(self,stage='development'):
        run=self.studies['U']/'actual-run';(run/'workspace').mkdir(parents=True);(run/'inputs').mkdir()
        (run/'workspace/final.png').write_bytes(b'engineering render');(run/'workspace/scene.blend').write_bytes(b'engineering scene')
        reference=self.root/'reference.png';reference.write_bytes(b'engineering reference')
        evaluation=self.root/'evaluation';evaluation.mkdir()
        pilot_report.save(run/'result.json',{'sdk_status':'completed','delivery':{'status':'files_present_unvalidated'}})
        pilot_report.save(evaluation/'feedback.json',{'human_review':{'status':'complete','result':{'main_defects':[{'problem':'fixture observation','evidence_ids':['BASE']}]}}})
        job={'task_id':'D1','status':'finished','reference_image':str(reference),'student_run':str(run),'evaluation_directory':str(evaluation),'errors':[]}
        study={'status':'started','rounds':[{'round':1,'status':'started','jobs':[job],'candidates':[]}]}
        pilot_report.save(self.studies['U']/'study.json',study)
        return run,job

    def test_pre_freeze_does_not_even_stat_heldout_reference(self):
        job={'task_id':'T1','reference_image':str(self.heldout),'student_run':str(self.root/'must-not-open'),'status':'prepared'}
        pilot_report.save(self.studies['U']/'study.json',{'status':'started','rounds':[{'round':1,'jobs':[job]}]})
        original=Path.is_file
        def guarded(path):
            if path==self.heldout:raise AssertionError('heldout was accessed before freeze')
            return original(path)
        with patch.object(Path,'is_file',guarded):result=pilot_report.create(self.plan)
        self.assertFalse(result['heldout_opened']);self.assertEqual(result['samples'],0)
        self.assertNotIn(str(self.heldout),Path(result['comparison']).read_text())

    def test_actual_render_anonymized_and_costs_classified(self):
        run,job=self.write_run();bridge=run/'bridge';bridge.mkdir()
        (bridge/'model_requests.jsonl').write_text('{"request_id":"x"}\n')
        (bridge/'token_usage.jsonl').write_text('{"request_id":"x","usage":{"input_tokens":10,"output_tokens":5}}\n')
        budget=GlobalBudget(self.budget);budget.register_finished_session(run,'U','development','completed')
        budget.register_external('failed-probe','preflight','probe',1,None,1,'fixture','failed')
        result=pilot_report.create(self.plan);page=Path(result['comparison']).read_text();report=Path(result['report']).read_text()
        self.assertEqual(result['samples'],1);self.assertNotIn(str(run),page);self.assertNotIn('studies/U',page)
        self.assertIn('fixture observation',report);self.assertIn('U | Student 在线执行 | 1 | 1 | 15',report)
        self.assertIn('美元费用未知',report);self.assertIn('provisional',report)
        key=json.loads(Path(result['private_mapping']).read_text());alias=key[str(run)]['alias']
        self.assertEqual((Path(result['comparison']).parent/'assets'/(alias+'-image.png')).read_bytes(),b'engineering render')
        pilot_report.create(self.plan);self.assertEqual(json.loads(Path(result['private_mapping']).read_text())[str(run)]['alias'],alias)

    def test_frozen_final_results_can_be_shown(self):
        _,job=self.write_run();final=self.studies['U']/'final-run';(final/'workspace').mkdir(parents=True)
        (final/'workspace/final.png').write_bytes(b'final engineering render')
        job=dict(job,task_id='T1',reference_image=str(self.heldout),student_run=str(final))
        for directory in self.studies.values():pilot_report.save(directory/'frozen_version.json',{'library':'fixture'})
        pilot_report.save(self.state,{'status':'frozen','completed':['U1','H1','U2','H2']})
        pilot_report.save(self.studies['U']/'final_test/results.json',{'jobs':[job]})
        result=pilot_report.create(self.plan)
        self.assertTrue(result['heldout_opened'])
        self.assertIn('迁移任务 T1',Path(result['report']).read_text())
        self.assertIn(b'synthetic heldout',[p.read_bytes() for p in (Path(result['comparison']).parent/'assets').glob('*reference*')])

    def test_private_output_rejected_inside_git(self):
        repo=self.root/'repo';repo.mkdir();subprocess.run(['git','init','-q',str(repo)],check=True)
        with self.assertRaises(ValueError):pilot_report.create(self.plan,repo/'report')

    def test_interrupted_pair_keeps_planned_jobs_without_comparison(self):
        job={'task_id':'S1','student_run':str(self.root/'unstarted'),'status':'prepared','errors':[]}
        pilot_report.save(self.studies['U']/'study.json',{'status':'stopped','rounds':[{'round':1,'status':'interrupted',
            'jobs':[],'candidates':[{'index':1,'status':'interrupted'}]}]})
        pilot_report.save(self.studies['U']/'rounds/R001/candidates/C01/paired_validation/validation.json',{'jobs':[job]})
        result=pilot_report.create(self.plan)
        self.assertEqual(result['samples'],1)
        self.assertIn('选择任务 S1',Path(result['report']).read_text())
        self.assertIn('未产生渲染',Path(result['comparison']).read_text())


if __name__=='__main__':unittest.main()
