"""Offline linkage checks: real saved records, synthetic claims, no research findings."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))

from contrast_evidence import contrast_input, link_ctcd_evidence
from rsi_evidence import trajectory_catalog
from trajectory_execution import link_semantic_evidence


class ContrastEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        exploration = ROOT / 'experiments/experiment_02_teacher_guided_exploration/runs'
        cls.catalog = trajectory_catalog([
            ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1',
            exploration / 'S01-E3-R1', exploration / 'S02-E4-R1', exploration / 'S03-E4-R1',
            exploration / 'S01-E4-R1'])

    def pair(self, first=('R1', 'R1-X2'), second=('R1', 'R1-X3')):
        return {'states': [], 'transitions': [
            {'id': 'synthetic-t1', 'trajectory_id': first[0], 'before': None, 'after': None,
             'evidence_ids': [first[1]]},
            {'id': 'synthetic-t2', 'trajectory_id': second[0], 'before': None, 'after': None,
             'evidence_ids': [second[1]]}]}

    def expanded(self, states, group=None):
        group = group or {'id': 'synthetic-g', 'transition_ids': ['synthetic-t1', 'synthetic-t2']}
        return contrast_input(states, {'groups': [group]}, self.catalog)

    def test_actual_rebuilds_and_checkpoint_cross_trajectory_are_linked_without_semantic_claim(self):
        declarations = self.pair()
        original = copy.deepcopy(declarations)
        group = self.expanded(declarations)['comparison_groups'][0]
        self.assertEqual(declarations, original)
        self.assertEqual(group['evidence_linkage']['distinct_attempts'], 2)
        self.assertEqual(group['evidence_linkage']['comparison_scope'], 'within_trajectory')
        self.assertEqual(group['evidence_linkage']['status'], 'eligible_for_semantic_assessment')
        self.assertEqual([a['execution_id'] for a in group['attempts']], ['R1-X2', 'R1-X3'])
        cross = self.expanded(self.pair(second=('R2', 'R2-X1')))['comparison_groups'][0]
        self.assertEqual(cross['evidence_linkage']['comparison_scope'], 'cross_trajectory')
        self.assertTrue(cross['attempts'][1]['initial_checkpoint'])
        checkpoint = self.expanded(self.pair(('R2', 'R2-X1'), ('R5', 'R5-X1')))['comparison_groups'][0]
        self.assertEqual(checkpoint['evidence_linkage']['comparison_scope'], 'cross_trajectory')
        self.assertEqual(checkpoint['attempts'][0]['initial_checkpoint'], checkpoint['attempts'][1]['initial_checkpoint'])

    def test_image_only_failed_and_candidate_attempts_remain_available(self):
        for first, second in [(('R4', 'R4-X2'), ('R4', 'R4-X3')),
                              (('R4', 'R4-X1'), ('R4', 'R4-X2')),
                              (('R3', 'R3-X2'), ('R3', 'R3-X3'))]:
            group = self.expanded(self.pair(first, second))['comparison_groups'][0]
            self.assertEqual(group['evidence_linkage']['distinct_attempts'], 2)
            self.assertEqual(len(group['attempts']), 2)
        images = self.expanded(self.pair(('R4', 'R4-X2'), ('R4', 'R4-X3')))['comparison_groups'][0]
        self.assertTrue(all(a['renders'] and not a['scene_states'] for a in images['attempts']))
        failure = self.expanded(self.pair(('R4', 'R4-X1'), ('R4', 'R4-X2')))['comparison_groups'][0]
        self.assertTrue(failure['attempts'][0]['execution']['python_traceback_recorded'])

    def test_missing_wrong_trajectory_and_same_attempt_are_uncertain(self):
        for states in [self.pair(second=('R1', 'not-an-execution')),
                       self.pair(second=('R1', 'R2-X1')),
                       self.pair(second=('R1', 'R1-X2'))]:
            group = self.expanded(states)['comparison_groups'][0]
            self.assertEqual(group['evidence_linkage']['status'], 'uncertain')
        unknown = self.expanded(self.pair(), {'id': 'synthetic-g',
            'transition_ids': ['synthetic-t1', 'missing-transition']})
        self.assertTrue(unknown['unresolved'])
        self.assertEqual(unknown['comparison_groups'][0]['evidence_linkage']['status'], 'uncertain')

    def test_one_semantic_transition_cannot_automatically_compare_multiple_executions(self):
        single = self.pair()
        single['transitions'] = single['transitions'][:1]
        single['transitions'][0]['evidence_ids'] = ['R1-X2', 'R1-X3']
        group = self.expanded(single, {'id': 'synthetic-g', 'transition_ids': ['synthetic-t1']})
        self.assertEqual(group['comparison_groups'][0]['evidence_linkage']['status'], 'uncertain')

    def test_nonexistent_endpoint_and_missing_group_id_are_uncertain(self):
        states = self.pair()
        states['transitions'][0]['before'] = 'nonexistent-state'
        group = self.expanded(states)['comparison_groups'][0]
        self.assertEqual(group['evidence_linkage']['status'], 'uncertain')
        missing_id = contrast_input(self.pair(), {'groups': [
            {'transition_ids': ['synthetic-t1', 'synthetic-t2']}]}, self.catalog)
        self.assertEqual(missing_id['comparison_groups'][0]['evidence_linkage']['status'], 'uncertain')
        linked = link_ctcd_evidence({'hypotheses': [{'id': 'h', 'alignment_group_ids': ['unknown'],
            'transition_ids': ['synthetic-t1', 'synthetic-t2'], 'evidence_ids': ['R1-X2', 'R1-X3']}]}, missing_id)
        self.assertEqual(linked['hypotheses'][0]['contrast_evidence_linkage']['status'], 'unresolved_hypothesis')

    def test_group_evidence_from_unrelated_trajectory_is_not_accepted(self):
        group = self.expanded(self.pair(), {'id': 'synthetic-g',
            'transition_ids': ['synthetic-t1', 'synthetic-t2'], 'evidence_ids': ['R2-X1']})
        self.assertEqual(group['comparison_groups'][0]['evidence_linkage']['status'], 'uncertain')

    def test_hypothesis_requires_actual_group_and_at_least_two_in_group_attempts(self):
        comparisons = self.expanded(self.pair())
        valid = {'id': 'synthetic-h', 'alignment_group_ids': ['synthetic-g'],
                 'transition_ids': ['synthetic-t1', 'synthetic-t2'], 'evidence_ids': ['R1-X2', 'R1-X3']}
        original = copy.deepcopy(valid)
        result = link_ctcd_evidence({'hypotheses': [valid]}, comparisons)['hypotheses'][0]
        self.assertEqual(valid, original)
        self.assertEqual(result['contrast_evidence_linkage']['status'], 'eligible_for_semantic_assessment')
        for changes in [{'alignment_group_ids': ['missing']}, {'transition_ids': ['synthetic-t1']},
                        {'transition_ids': ['synthetic-t1', 'outside-group']},
                        {'evidence_ids': ['R2-X1']}, {'evidence_ids': ['missing-fact']}]:
            claim = {**valid, **changes}
            result = link_ctcd_evidence({'hypotheses': [claim]}, comparisons)['hypotheses'][0]
            self.assertEqual(result['contrast_evidence_linkage']['status'], 'unresolved_hypothesis')

    def test_render_state_and_unrelated_endpoints_remain_distinct(self):
        image = {'states': [{'id': 'before', 'trajectory_id': 'R4', 'evidence_ids': ['R4-INITIAL']},
                            {'id': 'after', 'trajectory_id': 'R4', 'evidence_ids': ['R4-X2-IMG1']}],
                 'transitions': [{'id': 't', 'trajectory_id': 'R4', 'before': 'before', 'after': 'after',
                                  'evidence_ids': ['R4-X2']}]}
        linked = link_semantic_evidence(image, self.catalog)
        self.assertEqual(linked['states'][1]['evidence_linkage']['status'], 'references_resolved_semantics_unverified')
        self.assertTrue(linked['transitions'][0]['evidence_linkage']['attempt_checks'][0]['render_or_observation_after'])
        unrelated = {'states': [{'id': 'before', 'trajectory_id': 'R1', 'evidence_ids': ['R1-X3-S2']},
                                {'id': 'after', 'trajectory_id': 'R1', 'evidence_ids': ['R1-X2-S2']}],
                     'transitions': [{'id': 't', 'trajectory_id': 'R1', 'before': 'before', 'after': 'after',
                                      'evidence_ids': ['R1-X2', 'R1-X3']}]}
        linked = link_semantic_evidence(unrelated, self.catalog)
        self.assertEqual(linked['transitions'][0]['evidence_linkage']['status'], 'uncertain')

    def test_controller_passes_qualified_ctcd_output_to_acquisition_offline(self):
        sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'analysis')]
        from rsi_fixture import OfflineController, configuration
        from run_capability_acquisition import write
        import run_rsi

        with tempfile.TemporaryDirectory(prefix='ctcd-linkage-test-') as temporary:
            root = Path(temporary)
            config = configuration(root / 'study')
            config['limits']['rounds'] = 1
            source = root / 'configuration.json'
            write(source, config)
            directory = run_rsi.prepare(source)
            OfflineController(directory).run()
            current = directory / 'rounds/R001'
            raw = json.loads((current / 'research/ctcd/research.json').read_text())['output']
            linked = json.loads((current / 'research/ctcd/evidence_linkage.json').read_text())
            acquisition = json.loads((current / 'candidates/C01/acquisition/inputs/research.json').read_text())
            self.assertNotIn('contrast_evidence_linkage', raw['hypotheses'][0])
            self.assertEqual(linked['hypotheses'][0]['contrast_evidence_linkage']['status'], 'unresolved_hypothesis')
            self.assertEqual(acquisition['knowledge'], linked)


if __name__ == '__main__':
    unittest.main()
