"""No-model checks of the fixed pilot order and freeze boundary."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'harness'),str(ROOT/'analysis')]
import run_pilot
from run_capability_acquisition import write
from rsi_evidence import read

class FakeController:
    def __init__(self,directory):
        self.directory=Path(directory);self.config=read(self.directory/'configuration.json');self.record=read(self.directory/'study.json')
    def save(self):write(self.directory/'study.json',self.record)
    def monitor(self):pass
    def round(self,number):
        self.record['rounds'].append({'round':number,'status':'completed','selection':{'decision':'keep_parent'}});self.save()
    def final_test(self):
        assert self.record['status']=='completed' and (self.directory/'frozen_version.json').is_file()
        write(self.directory/'migration_result.json',{'tasks':self.config['tasks']['final'],'repeat':self.config['limits']['final_repeats']})

class PilotSchedule(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.plan={'state_file':str(self.root/'state.json'),'global_budget':str(self.root/'budget.json'),
                   'studies':{n:str(self.root/n) for n in 'BUH'},
                   'configurations':{n:str(self.root/(n+'.json')) for n in 'BUH'},
                   'migration_tasks':[{'id':'T1','reference_image':'/private/heldout/T1.png'}, {'id':'T2','reference_image':'/private/heldout/T2.png'}]}
        self.plan_file=self.root/'plan.json';write(self.plan_file,self.plan)
        for n in 'BUH':write(self.root/(n+'.json'),{'name':n,'output_directory':str(self.root/n),'tasks':{'final':[]},'limits':{},'selection_protocol':{}})
    def setup_study(self,config):
        value=read(config);directory=Path(value['output_directory']);directory.mkdir()
        write(directory/'configuration.json',value);write(directory/'study.json',{'status':'prepared','current_library':'/private/K0','versions':[{'id':'V000','library':'/private/K0'}],'rounds':[]})
    def test_fixed_order_freeze_then_heldout_migration(self):
        with patch.object(run_pilot.run_rsi,'prepare',side_effect=self.setup_study),patch.object(run_pilot.run_rsi,'Controller',FakeController),patch('global_budget.GlobalBudget.advance_to_validation'):
            run_pilot.prepare(self.plan_file)
            for n in 'BUH':self.assertEqual(read(self.root/n/'configuration.json')['tasks']['final'],[])
            with self.assertRaises(ValueError):run_pilot.phase(self.plan_file,'H1')
            with self.assertRaises(ValueError):run_pilot.freeze(self.plan_file)
            for phase in run_pilot.ORDER:run_pilot.phase(self.plan_file,phase)
            self.assertFalse((self.root/'U'/'frozen_version.json').exists())
            run_pilot.freeze(self.plan_file)
            run_pilot.migrate(self.plan_file,'B')
            self.assertEqual(read(self.root/'B/migration_result.json')['repeat'],2)
            self.assertEqual(read(self.root/'U/configuration.json')['tasks']['final'],[])
            with self.assertRaises(ValueError):run_pilot.migrate(self.plan_file,'B')
    def test_budget_ledger_accepts_development_and_migration_registration(self):
        from global_budget import GlobalBudget
        def register(session):
            session.mkdir(parents=True,exist_ok=True);(session/'bridge').mkdir();(session/'bridge/model_requests.jsonl').write_text('')
            budget=GlobalBudget(os.environ['SCENE_RSI_GLOBAL_BUDGET'])
            budget.reserve(session,os.environ['SCENE_RSI_BUDGET_CONDITION'],os.environ['SCENE_RSI_BUDGET_PURPOSE'],1)
            budget.finish(session,'completed')
        class BudgetController(FakeController):
            def round(self,number):
                register(self.directory/('round_session_'+str(number)));super().round(number)
            def final_test(self):
                register(self.directory/'migration_session');super().final_test()
        with patch.dict(os.environ,{},clear=False),patch.object(run_pilot.run_rsi,'prepare',side_effect=self.setup_study),patch.object(run_pilot.run_rsi,'Controller',BudgetController):
            run_pilot.prepare(self.plan_file)
            for phase in run_pilot.ORDER:run_pilot.phase(self.plan_file,phase)
            run_pilot.freeze(self.plan_file);run_pilot.migrate(self.plan_file,'B')
            state=read(self.root/'budget.json')
            self.assertEqual(state['phase'],'validation_migration')
            values=list(state['sessions'].values())
            self.assertEqual(sum(v['purpose']=='development' for v in values),4)
            self.assertEqual(sum(v['purpose']=='validation_migration' for v in values),1)
    def test_failed_round_stops_and_is_not_retried(self):
        with patch.object(run_pilot.run_rsi,'prepare',side_effect=self.setup_study),patch.object(run_pilot.run_rsi,'Controller',FakeController):
            run_pilot.prepare(self.plan_file)
            with patch.object(FakeController,'round',side_effect=RuntimeError('engineering failure')):
                with self.assertRaises(RuntimeError):run_pilot.phase(self.plan_file,'U1')
            self.assertEqual(read(self.root/'state.json')['status'],'stopped')
            with self.assertRaises(ValueError):run_pilot.phase(self.plan_file,'U1')

if __name__=='__main__':unittest.main()
