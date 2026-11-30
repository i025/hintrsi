"""Actual feedback is citable without exposing the frozen evaluator library."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
from contrast_evidence import contrast_input, link_ctcd_evidence
from rsi_evidence import trajectory_catalog
from run_capability_improvement import evidence_view
from run_rsi import run_evidence


class PilotEvaluationEvidence(unittest.TestCase):
    def test_recorded_feedback_id_resolves_in_actual_view_and_j_stays_hidden(self):
        run = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            evaluation = root / 'evaluation'
            review = evaluation / 'human_review/review'
            (review / 'inputs/J').mkdir(parents=True)
            (review / 'inputs/J/secret-workflow.md').write_text('ENGINEERING PRIVATE FIXTURE')
            (review / 'feedback.json').write_text('{"status":"complete"}')
            (evaluation / 'feedback.json').write_text('{"human_review":{"result":{"status":"complete"}}}')
            catalog = trajectory_catalog([run], {str(run): [str(evaluation)]})
            fact = next(row for row in catalog[0]['evidence_records'] if row['id'] == 'R1-E1')
            self.assertEqual(fact['path'], str(evaluation / 'feedback.json'))
            self.assertTrue(fact['available'])
            selections, files = evidence_view(root / 'view', run_evidence(run, [evaluation]), '/evidence', 'evidence')
            available = {row['source']: row for row in files if row['available']}
            mounted = available[fact['path']]['path']
            self.assertEqual(json.loads((root / 'view' / mounted.lstrip('/')).read_text())['human_review']['result']['status'], 'complete')
            self.assertNotIn(str(review / 'inputs/J/secret-workflow.md'), available)
            states = {'states': [{'id': 's1', 'trajectory_id': 'R1', 'evidence_ids': ['R1-X2-S2']},
                                 {'id': 's2', 'trajectory_id': 'R1', 'evidence_ids': ['R1-X3-S2']}],
                      'transitions': [{'id': 't1', 'trajectory_id': 'R1', 'before': None, 'after': 's1', 'evidence_ids': ['R1-X2']},
                                      {'id': 't2', 'trajectory_id': 'R1', 'before': 's1', 'after': 's2', 'evidence_ids': ['R1-X3']}]}
            expanded = contrast_input(states, {'groups': [{'id': 'g1', 'transition_ids': ['t1', 't2']}]}, catalog)
            output = {'hypotheses': [{'id': 'h1', 'alignment_group_ids': ['g1'], 'transition_ids': ['t1', 't2'],
                                      'evidence_ids': ['R1-X2', 'R1-X3', 'R1-E1'],
                                      'evidence_explanations': {'R1-E1': 'ENGINEERING FIXTURE ONLY'}}]}
            linked = link_ctcd_evidence(output, expanded, {'files': files, 'selections': {'evidence': selections}})
            citation = next(item for item in linked['hypotheses'][0]['contrast_evidence_linkage']['citations'] if item['id'] == 'R1-E1')
            self.assertEqual(citation['category'], 'auxiliary')
            self.assertEqual(linked['hypotheses'][0]['contrast_evidence_linkage']['status'], 'eligible_for_semantic_assessment')
            without_feedback = [row for row in files if row['source'] != fact['path']]
            linked = link_ctcd_evidence(output, expanded, {'files': without_feedback})
            citation = next(item for item in linked['hypotheses'][0]['contrast_evidence_linkage']['citations'] if item['id'] == 'R1-E1')
            self.assertEqual(citation['category'], 'invalid')

    def test_missing_feedback_is_unknown_even_if_evaluation_directory_exists(self):
        run = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1'
        with tempfile.TemporaryDirectory() as temp:
            evaluation = Path(temp)
            catalog = trajectory_catalog([run], {str(run): [str(evaluation)]})
            fact = next(row for row in catalog[0]['evidence_records'] if row['id'] == 'R1-E1')
            self.assertFalse(fact['available'])
            self.assertEqual(fact['path'], str(evaluation / 'feedback.json'))


if __name__ == '__main__':
    unittest.main()
