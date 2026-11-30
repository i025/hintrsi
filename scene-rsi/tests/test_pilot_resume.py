"""Engineering-only recovery checks; saved U1 outputs and fake downstream agents."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'harness'),str(ROOT/'analysis')]
import run_pilot
import run_rsi
from run_capability_acquisition import write
from rsi_evidence import read

ACTUAL=Path('/srv/lab-disks/disk2/users/xymo/Documents/Codex/2026-11-18/files-mentioned-by-the-user-hint/scene-rsi-pilot-private/studies/U')

class OfflineRecovery(run_rsi.Controller):
    def __init__(self,directory):
        super().__init__(directory);self.called=[];self.role_inputs={}
    def execute_student(self,*args,**kwargs):raise AssertionError('Student must not be rerun')
    def finish_job(self,*args,**kwargs):raise AssertionError('Existing Student must not be rerun')
    def explore(self,*args,**kwargs):raise AssertionError('Teacher must not be rerun')
    def role(self,root,role,library,inputs,evidence):
        self.called.append(role);self.role_inputs[role]=inputs
        if role in ('gaps','states','teacher'):raise AssertionError('Existing research must not be rerun')
        output={'alignment':{'groups':[]},'ctcd':{'hypotheses':[]},'acquisition':{'decision':'no_change'}}[role]
        path=Path(root)/role;path.mkdir(parents=True)
        write(path/'research.json',{'status':'collected','output':output,'kind':'OFFLINE_ENGINEERING_FIXTURE'})
        write(path/'inputs/evidence_index.json',{'files':[]})
        return output,path

class ResumeTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='rsi-resume-test-');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
    def test_existing_u1_states_and_gap_reused_with_no_self_history(self):
        if not (ACTUAL/'rounds/R001/research/states/research.json').is_file():self.skipTest('Recorded U1 not available')
        source_round=ACTUAL/'rounds/R001';directory=self.root/'U';round_root=directory/'rounds/R001';round_root.mkdir(parents=True)
        config=read(ACTUAL/'configuration.json');study=read(ACTUAL/'study.json');record=study['rounds'][-1]
        originals={}
        for role in ['gaps','states']:
            source=source_round/'research'/role;target=round_root/'research'/role
            for name in ['research.json','input.json','inputs/evidence_index.json']:
                src=source/name
                if src.exists():
                    (target/name).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,target/name)
                    originals[target/name]=(target/name).read_bytes()
            for name in ['session/capture','session/workspace/posthoc']:
                src=source/name
                if src.is_dir():shutil.copytree(src,target/name,dirs_exist_ok=True)
            record['modules'][role]=str(target/'research.json')
        history_index=round_root/'experience_index.json';write(history_index,read(source_round/'experience_index.json'))
        study['history']=[{'round':1,'index':str(history_index)}];study['execution_sessions']=[]
        write(directory/'configuration.json',config);write(directory/'study.json',study)
        controller=OfflineRecovery(directory);controller.round(1,resume_states=True)
        self.assertEqual(controller.called,['alignment','ctcd','acquisition'])
        aligned_input=controller.role_inputs['alignment']['states']
        self.assertTrue(aligned_input['states'])
        origins=controller.role_inputs['ctcd']['comparisons']['teacher_evidence']
        self.assertTrue(any(row['kind'].startswith('teacher_reported_') for row in origins))
        self.assertEqual(controller.record['rounds'][-1]['status'],'completed')
        self.assertEqual(len(controller.record['history']),1)
        scope=controller.record['rounds'][-1]['learning_sources']
        self.assertEqual(len(scope['trajectory_sources']),1)
        self.assertEqual(scope['history_records'],[])
        self.assertEqual(controller.record['rounds'][-1]['recovery']['from'],'saved_states')
        for path,content in originals.items():self.assertEqual(path.read_bytes(),content)
    def test_resume_runner_archives_originals_and_updates_order(self):
        from test_pilot_schedule import FakeController
        from global_budget import GlobalBudget
        directory=self.root/'U';round_root=directory/'rounds/R001';round_root.mkdir(parents=True)
        config={'tasks':{'final':[]},'limits':{},'selection_protocol':{}}
        failure={'phase':'U1','type':'AttributeError','message':"'str' object has no attribute 'get'"}
        state={'status':'stopped','next_phase':'U1','completed':[],'error':failure,'migration':{}}
        write(directory/'configuration.json',config)
        write(directory/'study.json',{'status':'stopped','current_library':'/K0','versions':[{'id':'V000','library':'/K0'}],
            'rounds':[{'round':1,'status':'failed','error':failure}]})
        for name in ['round.json','experience_index.json','source_selection.json']:write(round_root/name,{'kind':'ORIGINAL_FAILED_RECORD'})
        state_file=self.root/'state.json';write(state_file,state)
        plan={'state_file':str(state_file),'global_budget':str(self.root/'budget.json'),
              'studies':{'B':str(self.root/'B'),'U':str(directory),'H':str(self.root/'H')}}
        plan_file=self.root/'plan.json';write(plan_file,plan)
        class Stub(FakeController):
            def round(self,number,resume_states=False):
                assert number==1 and resume_states
                self.record['rounds'][-1]['status']='completed';self.save()
        with patch.object(run_pilot.run_rsi,'Controller',Stub):run_pilot.resume_states(plan_file,'U1')
        saved=round_root/'recovery_before_states_resume'
        self.assertEqual(read(saved/'run_state.json'),state)
        self.assertEqual(read(saved/'round.json')['kind'],'ORIGINAL_FAILED_RECORD')
        self.assertTrue((saved/'recovery_source/run_rsi.py').is_file())
        self.assertEqual(read(state_file)['completed'],['U1'])
        self.assertEqual(read(state_file)['next_phase'],'H1')
        with self.assertRaises(ValueError):run_pilot.resume_states(plan_file,'U1')


class TeacherFormatTest(unittest.TestCase):
    def test_actual_list_of_origins_retains_source_pointers(self):
        from contrast_evidence import teacher_evidence
        if not (ACTUAL/'rounds/R001/round.json').is_file():self.skipTest('Recorded U1 not available')
        plans=read(ACTUAL/'rounds/R001/round.json')['teacher_plans']
        output=plans[0]['output'];self.assertIsInstance(output['knowledge_origins'],list)
        records=teacher_evidence(plans)
        origins=[x for x in records if x['kind'].startswith('teacher_reported_')]
        self.assertEqual(len(origins),len(output['knowledge_origins']))
        for index,row in enumerate(origins):
            self.assertTrue(row['pointer'].endswith('/knowledge_origins/'+str(index)))
            self.assertEqual(row['content'],output['knowledge_origins'][index])

if __name__=='__main__':unittest.main()
