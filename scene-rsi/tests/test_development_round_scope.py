"""Offline evidence-scope and task-routing tests; no research calls or claims."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'harness'),str(ROOT/'analysis')]
import run_rsi as rsi
import run_research_agent as research
from run_capability_acquisition import write

class DevelopmentRoundScope(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='rsi-dev-scope-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.round1=self.root/'rounds/R001'
        self.previous=self.make_job(self.round1/'development/D1-R1')
        self.branch=self.make_job(self.round1/'branches/B1')
        self.selection=self.make_job(self.round1/'candidates/C01/paired_validation/selection-run')
        comparison=self.round1/'candidates/C01/comparison.json'
        write(comparison,{'secret':'ENGINEERING_SELECTION_MARKER','pairs':[{'candidate':{'attempt':self.selection}}]})
        index=self.round1/'experience_index.json'
        write(index,{'round':1,'learning_sources':{'trajectory_sources':[], 'gt_sources':[]},
            'jobs':[self.previous,self.branch,self.selection],
            'candidates':[{'comparison':str(comparison)}],
            'selection':{'secret':'ENGINEERING_SELECTION_MARKER'}})
        self.current=self.make_job(self.root/'rounds/R002/development/D2-R1')
        self.controller=rsi.Controller.__new__(rsi.Controller)
        self.controller.config={'development_per_round':True,'use_history':True,'trajectory_limit':None,
            'mechanisms':{'knowledge_source':'trajectory','gt':False}, 'historical_evaluations':{},
            'evidence':[],'development_gt':[],
            'tasks':{'development':[{'id':'D1'},{'id':'D2'}]}}
        self.controller.record={'history':[{'round':1,'index':str(index)}],
            'current_library':None,'rounds':[{},{}],
            'versions':[{'id':'V000','library':None,'source':str(comparison)}]}
    def make_job(self, run):
        evaluation=run.parent/(run.name+'-evaluation')
        write(run/'capture/trajs.json',{'trajectories':{'main_agent':'','sub_agent':[]},'metadata':{}})
        write(run/'status.json',{'status':'ENGINEERING_FIXTURE'})
        write(evaluation/'feedback.json',{'kind':'ENGINEERING_FIXTURE','run':str(run)})
        (run/'workspace').mkdir(exist_ok=True)
        return {'student_run':str(run),'evaluation_directory':str(evaluation)}
    def test_rounds_use_distinct_registered_development_task_and_legacy_unchanged(self):
        config=self.controller.config
        self.assertEqual(rsi.development_tasks(config,1)[0][1]['id'],'D1')
        self.assertEqual(rsi.development_tasks(config,2)[0][1]['id'],'D2')
        config['development_per_round']=False
        self.assertEqual([t['id'] for _,t in rsi.development_tasks(config,1)],['D1','D2'])
    def test_prior_development_and_branches_only_reach_real_research_evidence_view(self):
        bundle=self.controller.learning_sources([self.current['student_run']],[self.current])
        paths=bundle['scope']['trajectory_sources']
        self.assertEqual(paths,[self.current['student_run'],self.previous['student_run'],self.branch['student_run']])
        self.assertEqual(bundle['scope']['history_records'],[])
        self.assertFalse(any('paired_validation' in p or 'comparison' in p or 'experience_index' in p for p in bundle['evidence']))
        context=self.controller.context()
        self.assertNotIn('ENGINEERING_SELECTION_MARKER',json.dumps(context))
        self.assertNotIn('comparison.json',json.dumps(context))
        config={'role':'gaps','library':None,'inputs':{'context':context,'trajectories':bundle['catalog'],'evaluations':bundle['evaluations']},
            'evidence':bundle['evidence'],'development_gt':[],'budget':{'seconds':30,'calls':2,'cpus':[0],'port':19999}}
        output=research.prepare(self.root/'role',config)
        evidence=rsi.read(output/'inputs/evidence_index.json')
        visible=[x['source'] for x in evidence['files']]
        self.assertIn(self.previous['student_run']+'/capture/trajs.json',visible)
        self.assertIn(self.branch['evaluation_directory']+'/feedback.json',visible)
        self.assertFalse(any('paired_validation' in x or 'experience_index' in x or 'comparison' in x for x in visible))
        combined=(output/'inputs/research.json').read_text()+''.join(Path(f).read_text() for f in visible if Path(f).suffix=='.json')
        self.assertNotIn('ENGINEERING_SELECTION_MARKER',combined)
    def test_missing_provenance_and_unauthorized_gt_not_opened(self):
        index=Path(self.controller.record['history'][0]['index'])
        for scope in [None,{'gt_sources':['/private/gt.blend']}]:
            value=rsi.read(index);value['learning_sources']=scope;write(index,value)
            self.assertEqual(rsi.development_history_jobs(self.controller.record['history'],False),[])

if __name__=='__main__':unittest.main()
