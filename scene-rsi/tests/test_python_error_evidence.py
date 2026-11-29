"""Regression: real and synthetic Blender Python failures, no models or Blender calls."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
from trajectory_execution import execution_evidence, link_semantic_evidence
from rsi_evidence import trajectory_catalog
from contrast_evidence import contrast_input, link_ctcd_evidence
import run_research_agent as research
from run_capability_acquisition import write


class PythonFailure(unittest.TestCase):
    def test_real_syntax_error_with_zero_exit(self):
        run = ROOT / 'experiments/experiment_02_teacher_guided_exploration/runs/S01-E3-R1'
        execution = next(row for row in execution_evidence(run, 'R2', None, [])['executions'] if row['id'] == 'R2-X3')
        self.assertEqual(execution['execution_result']['exit_code'], 0)
        self.assertEqual(execution['status'], 'command_succeeded')  # OS process status
        self.assertFalse(execution['python_traceback_recorded'])  # Preserve prior literal field.
        self.assertTrue(execution['python_error_recorded'])
        self.assertEqual(execution['python_execution_status'], 'failed_recorded')
        self.assertTrue(any('SyntaxError:' in row['text'] for row in execution['log_evidence']))

    def test_error_markers_and_missing_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)
            capture=run/'capture/blender_1'
            write(capture/'command.json', {'argv':['--python-expr','bad']})
            write(capture/'result.json', {'exit_code':0})
            def record(): return execution_evidence(run, 'R', None, [])['executions'][0]
            self.assertIsNone(record()['python_error_recorded'])
            (capture/'stderr.log').write_text('  File "<string>", line 1\nSyntaxError: invalid syntax\n')
            self.assertTrue(record()['python_error_recorded'])
            self.assertFalse(record()['python_traceback_recorded'])
            (capture/'stderr.log').write_text('Traceback (most recent call last):\nValueError: failure\n')
            self.assertTrue(record()['python_error_recorded'])
            self.assertTrue(record()['python_traceback_recorded'])
            (capture/'stderr.log').write_text('')
            self.assertFalse(record()['python_error_recorded'])

    def test_failure_is_explicit_in_ctcd_and_retained_as_negative_evidence(self):
        run = ROOT / 'experiments/experiment_02_teacher_guided_exploration/runs/S01-E3-R1'
        catalog = trajectory_catalog([run])
        states = {'states': [], 'transitions': [
            {'id':'failed','trajectory_id':'R1','before':None,'after':None,'evidence_ids':['R1-X3']},
            {'id':'other','trajectory_id':'R1','before':None,'after':None,'evidence_ids':['R1-X4']}]}
        linked=link_semantic_evidence(states, catalog)
        self.assertEqual(linked['transitions'][0]['evidence_linkage']['attempt_checks'][0]['python_execution_status'], 'failed_recorded')
        alignment={'groups':[{'id':'g','transition_ids':['failed','other']}]}
        comparison=contrast_input(linked,alignment,catalog)
        failure=comparison['comparison_groups'][0]['attempts'][0]['execution']
        self.assertEqual(failure['python_execution_status'], 'failed_recorded')
        hypotheses={'hypotheses':[{'id':'h','alignment_group_ids':['g'],'transition_ids':['failed','other'], 'evidence_ids':['R1-X3','R1-X4']}]}
        linked=link_ctcd_evidence(hypotheses,comparison)
        evidence=linked['hypotheses'][0]['contrast_evidence_linkage']
        self.assertEqual(evidence['status'],'eligible_for_semantic_assessment')
        self.assertEqual(evidence['matched_attempts'][0]['python_execution_status'],'failed_recorded')
        self.assertIn('recorded failure',evidence['citations'][0]['reason'])

    def test_gt_query_with_syntax_error_not_linked_as_success(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); session=root/'session'; capture=session/'capture/blender_1'
            source='/development_gt/001/scene.blend'
            cmd='blender -b /development_gt/001/scene.blend --python /app/query.py'
            events=[{'message':{'content':[{'id':'gt-call','name':'Bash','input':{'command':cmd}}]}},
                    {'message':{'content':[{'tool_use_id':'gt-call','is_error':False,'content':'Read blend: "'+source+'"\nfixture query'}],
                     'tool_use_result':{'stdout':'Read blend: "'+source+'"\nfixture query'}}}]
            write(session/'capture/trajs.json', {'trajectories':{'main_agent':'\n'.join(json.dumps(row) for row in events)}})
            write(capture/'command.json', {'argv':['-b',source,'--python','/app/query.py'],'cwd':'/app'})
            write(capture/'result.json', {'exit_code':0})
            (capture/'code').mkdir(exist_ok=True)
            (capture/'code/query.py').write_text("print('fixture query')\n")
            (capture/'stdout.log').write_text('Read blend: "'+source+'"\nfixture query')
            (capture/'stderr.log').write_text('')
            write(root/'inputs/evidence_index.json', {'files':[{'source':'/host/scene.blend','path':source,'scope':'development_gt','available':True}]})
            output={'queries':[{'id':'Q1','tool_use_ids':['gt-call'],'command':cmd,'source_blend':source}],
                    'findings':[{'id':'f','source_blend':source,'actual_blender_query_evidence':['Q1']}]}
            good=research.verify_execution(session,copy.deepcopy(output),'gt')
            self.assertTrue(good['implementation_evidence_linked'])
            (capture/'stderr.log').write_text('SyntaxError: invalid syntax\n')
            bad=research.verify_execution(session,copy.deepcopy(output),'gt')
            self.assertFalse(bad['implementation_evidence_linked'])
            self.assertEqual(bad['findings'], [])
            self.assertEqual(len(bad['unverified_claims']), 1)


if __name__ == '__main__': unittest.main()
