"""Offline tests: derived inspection sources do not change contrast eligibility."""
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))
from contrast_evidence import contrast_input, link_ctcd_evidence


class PosthocSourceLinkage(unittest.TestCase):
    def setUp(self):
        self.posthoc = '/states/workspace/posthoc/state.json'
        self.index = {'files': [
            {'path': '/evidence/x1', 'source': '/runs/r1/x1', 'available': True},
            {'path': '/evidence/x2', 'source': '/runs/r1/x2', 'available': True},
            {'path': '/evidence/state.json', 'source': self.posthoc, 'available': True}]}
        attempts = [{'trajectory_id': 'R1', 'execution_id': 'X' + str(i),
                     'transition_id': 'T' + str(i),
                     'execution': {'id': 'X' + str(i), 'source_versions': []},
                     'scene_states': []} for i in (1, 2)]
        self.comparisons = {'comparison_groups': [{'alignment': {'id': 'G'},
            'evidence_linkage': {'status': 'eligible_for_semantic_assessment'},
            'members': [{'transition': {'id': 'T' + str(i)}} for i in (1, 2)],
            'attempts': attempts}],
            'evidence_catalog': [{'id': 'X' + str(i), 'trajectory_id': 'R1',
                'available': True, 'path': '/runs/r1/x' + str(i)} for i in (1, 2)],
            'trajectory_roots': {'R1': '/runs/r1', 'R2': '/runs/r2'}}
        self.output = {'hypotheses': [{'alignment_group_ids': ['G'], 'transition_ids': ['T1', 'T2'],
            'evidence_ids': ['X1', 'X2'], 'auxiliary_evidence': [
                {'path': '/evidence/state.json', 'reason': 'Context for the selected attempt'}]}]}

    def linkage(self, owners):
        comparisons = copy.deepcopy(self.comparisons)
        comparisons['posthoc_sources'] = {self.posthoc: owners}
        return link_ctcd_evidence(self.output, comparisons, self.index)['hypotheses'][0]['contrast_evidence_linkage']

    def test_selected_trajectory_remains_auxiliary(self):
        result = self.linkage(['R1'])
        self.assertEqual(result['status'], 'eligible_for_semantic_assessment')
        self.assertEqual(result['auxiliary_files'][0]['category'], 'auxiliary')

    def test_wrong_trajectory_is_invalid(self):
        result = self.linkage(['R2'])
        self.assertEqual(result['status'], 'unresolved_hypothesis')
        self.assertEqual(result['auxiliary_files'][0]['category'], 'invalid')
        self.assertTrue(any('unselected trajectory' in row for row in result['uncertainties']))

    def test_conflict_and_unknown_are_unresolved(self):
        for owners in (['R1', 'R2'], [], [None]):
            with self.subTest(owners=owners):
                result = self.linkage(owners)
                self.assertEqual(result['status'], 'unresolved_hypothesis')
                self.assertEqual(result['auxiliary_files'][0]['category'], 'invalid')

    def test_ownership_does_not_replace_a_second_attempt(self):
        self.output['hypotheses'][0]['transition_ids'] = ['T1']
        self.output['hypotheses'][0]['evidence_ids'] = ['X1']
        self.assertEqual(self.linkage(['R1'])['status'], 'unresolved_hypothesis')

    def test_expanded_input_preserves_controller_mapping(self):
        owners = {self.posthoc: ['R1']}
        self.assertEqual(contrast_input({}, {}, [], owners)['posthoc_sources'], owners)


if __name__ == '__main__':
    unittest.main()
