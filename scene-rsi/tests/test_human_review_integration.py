"""Offline contract tests; stub results are not research evaluations."""
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'harness'),str(ROOT/'analysis')]
import human_review
import run_rsi
from run_capability_acquisition import write
from run_capability_improvement import evidence_view


class HumanReviewIntegration(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name);self.student=self.root/'student';(self.student/'workspace').mkdir(parents=True)
        (self.student/'inputs').mkdir();(self.student/'inputs/reference.png').write_bytes(b'fixture reference')
        (self.student/'workspace/scene.blend').write_bytes(b'fixture scene')
        (self.student/'workspace/final.png').write_bytes(b'fixture student render')

    def source(self,family):
        config={'student_run':str(self.student),'output_directory':str(self.root/family/'review'),
                'library':str(ROOT/('configs/human_review/J0' if family=='J0' else 'human_aligned_evaluator/capabilities/J-0.1')),
                'review_family':family,'budget':{'model':'gpt-6.1-terra','reasoning_effort':'low'}}
        path=self.root/(family+'.json');write(path,config);return path,config

    def test_missing_delivered_render_is_not_replaced_by_evaluator_render(self):
        (self.student/'workspace/final.png').unlink()
        source,config=self.source('J0')
        with patch.object(human_review,'evaluate') as evaluate:
            result=human_review.run(source)
        evaluate.assert_not_called()
        self.assertEqual(result['status'],'skipped')
        self.assertFalse(result['delivery']['final_render'])
        self.assertEqual(result['review_family'],'J0')
        self.assertEqual(json.loads((Path(config['output_directory'])/'integration_result.json').read_text()),result)

    def test_selected_library_and_actual_inputs_are_passed_without_group_context(self):
        for family in ['J0','Jstar']:
            source,config=self.source(family)
            def fake_evaluate(reference,scene,library,out,budget,render):
                Path(out).mkdir(parents=True)
                self.assertEqual(reference,self.student/'inputs/reference.png')
                self.assertEqual(scene,self.student/'workspace/scene.blend')
                self.assertEqual(render,self.student/'workspace/final.png')
                self.assertEqual(library,config['library'])
                self.assertEqual(budget,{'model':'gpt-6.1-terra','reasoning_effort':'low','blind_capability_version':True})
                return {'status':'complete','marker':'engineering fixture'}
            with patch.object(human_review,'evaluate',side_effect=fake_evaluate):result=human_review.run(source)
            self.assertEqual(result['review_family'],family)
            self.assertIsNone(result['score_mapping'])
            self.assertIsNone(result['preference_mapping'])
            self.assertEqual(result['result']['marker'],'engineering fixture')

    def test_only_observations_leave_the_evaluator_not_frozen_j_or_prompt(self):
        evaluation=self.root/'evaluation';review=evaluation/'human_review/review'
        for relative,content in [('feedback.json','{}'),('technical/result.json','{}'),
                                 ('human_review/review/feedback.json','{}'),('human_review/review/evidence/E0001/result.json','{}'),
                                 ('human_review/review/inputs/J/private.md','private J'),
                                 ('human_review/review/runtime/bridge/model_requests.jsonl','private prompt')]:
            path=evaluation/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(content)
        selected=[Path(path) for path in run_rsi.run_evidence(self.student,[evaluation])]
        self.assertIn(review/'feedback.json',selected)
        self.assertIn(review/'evidence',selected)
        for private in [review/'inputs/J/private.md',review/'runtime/bridge/model_requests.jsonl']:
            self.assertFalse(any(path==private or path in private.parents for path in selected))
        role=self.root/'role';role.mkdir()
        _,files=evidence_view(role,[str(p) for p in selected],'/evidence','evaluation')
        self.assertTrue(any(f['source']==str(review/'feedback.json') for f in files))
        self.assertTrue(any(f['source']==str(review/'evidence/E0001/result.json') for f in files))
        self.assertFalse(any('private J' in p.read_text() or 'private prompt' in p.read_text()
                             for p in (role/'evidence').rglob('*') if p.is_file()))

    def test_feedback_is_appended_and_review_session_is_accounted(self):
        evaluation=self.root/'evaluation';evaluation.mkdir()
        write(evaluation/'feedback.json',{'technical':{'status':'complete'},'visual':{'status':'complete'}})
        controller=run_rsi.Controller.__new__(run_rsi.Controller);controller.directory=self.root/'controller';controller.directory.mkdir()
        controller.config={'human_review':{'family':'Jstar','library':'/fixture/J','budget':{'model_calls':4,'seconds':10}},
                           'budgets':{'total':{'wall_seconds':1000,'model_calls':100,'reported_tokens':1000,'child_cpu_seconds':1000}}}
        controller.record={'execution_sessions':[]};controller.started=time.monotonic();controller.prior_costs={}
        controller.cpu_start=0;controller.allocated_calls=0
        def launch(label,argv,calls,seconds):
            source=Path(argv[-1]);config=json.loads(source.read_text())
            self.assertEqual(config['review_family'],'Jstar');self.assertEqual((calls,seconds),(4,10))
            output=Path(config['output_directory']);output.mkdir(parents=True)
            write(output/'integration_result.json',{'status':'complete','result':{'marker':'engineering fixture'}})
            bridge=output/'runtime/bridge';bridge.mkdir(parents=True)
            (bridge/'model_requests.jsonl').write_text('{"request_id":"fixture"}\n')
            (bridge/'token_usage.jsonl').write_text('{"request_id":"fixture","usage":{"input_tokens":10,"output_tokens":5}}\n')
        controller.launch=launch
        job={'job_id':'R1','student_run':str(self.student),'errors':[]}
        controller.human_review(job,evaluation)
        feedback=json.loads((evaluation/'feedback.json').read_text())
        self.assertEqual(feedback['visual']['status'],'complete')
        self.assertEqual(feedback['technical']['status'],'complete')
        self.assertEqual(feedback['human_review']['result']['marker'],'engineering fixture')
        self.assertEqual(controller.observe()['model_calls'],1)
        self.assertEqual(controller.observe()['reported_tokens'],15)


if __name__=='__main__':unittest.main()
