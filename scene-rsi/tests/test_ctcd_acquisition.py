"""Offline CTCD citation and acquisition wiring checks; no model or research claims."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'tests'), str(ROOT / 'analysis')]

from contrast_evidence import contrast_input, link_ctcd_evidence
from rsi_evidence import trajectory_catalog, read
from run_capability_acquisition import write
from rsi_fixture import OfflineController, configuration
import run_rsi


class CTCDCitationAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = trajectory_catalog([
            ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1',
            ROOT / 'experiments/experiment_02_teacher_guided_exploration/runs/S01-E3-R1'])
        cls.states = {'states': [
            {'id': 'engineering-s1', 'trajectory_id': 'R1', 'evidence_ids': ['R1-X2-S2']},
            {'id': 'engineering-s2', 'trajectory_id': 'R1', 'evidence_ids': ['R1-X3-S2']}],
            'transitions': [
                {'id': 'engineering-t1', 'trajectory_id': 'R1', 'before': None,
                 'after': 'engineering-s1', 'evidence_ids': ['R1-X2']},
                {'id': 'engineering-t2', 'trajectory_id': 'R1', 'before': 'engineering-s1',
                 'after': 'engineering-s2', 'evidence_ids': ['R1-X3']}]}
        cls.comparisons = contrast_input(cls.states, {'groups': [{'id': 'engineering-g',
            'transition_ids': ['engineering-t1', 'engineering-t2']}]}, cls.catalog)
        cls.index = {'files': [{'source': fact['path'], 'path': '/evidence/test/' + str(i), 'available': True}
                               for i, fact in enumerate(fact for row in cls.catalog for fact in row['evidence_records'])
                               if fact.get('available') and fact.get('path')]}

    def linked(self, refs, explanations=None, index=None):
        claim = {'id': 'engineering-h', 'alignment_group_ids': ['engineering-g'],
                 'transition_ids': ['engineering-t1', 'engineering-t2'],
                 'evidence_ids': ['R1-X2', 'R1-X3'] + refs,
                 'evidence_explanations': explanations or {}}
        result = link_ctcd_evidence({'hypotheses': [claim]}, self.comparisons,
                                    self.index if index is None else index)
        linkage = result['hypotheses'][0]['contrast_evidence_linkage']
        return linkage, {row['id']: row for row in linkage['citations']}

    def test_real_execution_facts_not_cited_upstream_are_directly_resolvable(self):
        facts = ['R1-X2-C1', 'R1-X2-S2', 'R1-X2-S2-Q2', 'R1-X2-IMG1',
                 'R1-T3-0', 'R1-U5-0', 'R1-U7-0-I0', 'R1-X3-C1', 'R1-X3-IMG1']
        linkage, citations = self.linked(facts)
        self.assertEqual(linkage['status'], 'eligible_for_semantic_assessment')
        self.assertTrue(all(citations[value]['category'] == 'direct' for value in facts), citations)
        catalog = {row['id']: row for row in self.comparisons['evidence_catalog']}
        for value in facts:
            fact = catalog[value]
            self.assertTrue(fact['available'])
            self.assertTrue(Path(fact['path']).is_file())
        self.assertEqual(catalog['R1-U7-0-I0']['locator']['event_index'], 7)

    def test_unrelated_fact_inside_semantic_endpoint_is_not_automatically_direct(self):
        states = copy.deepcopy(self.states)
        states['states'][0]['evidence_ids'].append('R1-FINAL-Q1')
        comparison = contrast_input(states, {'groups': [{'id': 'engineering-g',
            'transition_ids': ['engineering-t1', 'engineering-t2']}]}, self.catalog)
        claim = {'id': 'engineering-h', 'alignment_group_ids': ['engineering-g'],
            'transition_ids': ['engineering-t1', 'engineering-t2'],
            'evidence_ids': ['R1-X2', 'R1-X3', 'R1-FINAL-Q1']}
        result = link_ctcd_evidence({'hypotheses': [claim]}, comparison, self.index)['hypotheses'][0]
        citation = next(row for row in result['contrast_evidence_linkage']['citations'] if row['id'] == 'R1-FINAL-Q1')
        self.assertEqual(citation['category'], 'auxiliary')
        self.assertEqual(result['contrast_evidence_linkage']['status'], 'unresolved_hypothesis')

    def test_auxiliary_requires_explanation_and_is_not_contrast_proof(self):
        _, cited = self.linked(['R1-FINAL-Q1'], {'R1-FINAL-Q1': 'ENGINEERING_ONLY related context'})
        self.assertEqual(cited['R1-FINAL-Q1']['category'], 'auxiliary')
        linkage, cited = self.linked(['R1-FINAL-Q1'])
        self.assertNotEqual(cited['R1-FINAL-Q1']['category'], 'direct')
        self.assertEqual(linkage['status'], 'unresolved_hypothesis')

    def test_unknown_wrong_trajectory_and_unavailable_sources_are_not_direct(self):
        _, cited = self.linked(['R2-X1-C1', 'R1-X2-NOPE'])
        self.assertEqual(cited['R2-X1-C1']['category'], 'invalid')
        self.assertEqual(cited['R1-X2-NOPE']['category'], 'invalid')
        index = copy.deepcopy(self.index)
        fact = next(row for row in self.catalog[0]['evidence_records'] if row['id'] == 'R1-X2-C1')
        index['files'] = [row for row in index['files'] if row['source'] != fact['path']]
        linkage, cited = self.linked(['R1-X2-C1'], index=index)
        self.assertEqual(cited['R1-X2-C1']['category'], 'invalid')
        self.assertEqual(linkage['status'], 'unresolved_hypothesis')
        _, cited = self.linked([], index={'files': []})
        self.assertEqual(cited['R1-X2']['category'], 'invalid')
        self.assertEqual(cited['R1-X3']['category'], 'invalid')

    def test_auxiliary_file_must_be_mounted_and_not_from_another_trajectory(self):
        direct = ['R1-X2', 'R1-X3']
        claim = {'id': 'engineering-h', 'alignment_group_ids': ['engineering-g'],
            'transition_ids': ['engineering-t1', 'engineering-t2'], 'evidence_ids': direct,
            'auxiliary_evidence': [{'path': 'unmounted', 'reason': 'ENGINEERING_ONLY'}]}
        result = link_ctcd_evidence({'hypotheses': [claim]}, self.comparisons, self.index)['hypotheses'][0]
        self.assertEqual(result['contrast_evidence_linkage']['status'], 'unresolved_hypothesis')
        wrong = next(row for row in self.catalog[1]['evidence_records'] if row['id'] == 'R2-X1-C1')
        claim['auxiliary_evidence'] = [{'path': wrong['path'], 'reason': 'ENGINEERING_ONLY'}]
        result = link_ctcd_evidence({'hypotheses': [claim]}, self.comparisons, self.index)['hypotheses'][0]
        self.assertEqual(result['contrast_evidence_linkage']['auxiliary_files'][0]['category'], 'invalid')
        source = next(row for row in self.catalog[0]['evidence_records'] if row['id'] == 'R1-FINAL-Q1')
        claim['auxiliary_evidence'] = [{'path': source['path'], 'reason': 'ENGINEERING_ONLY'}]
        result = link_ctcd_evidence({'hypotheses': [claim]}, self.comparisons, self.index)['hypotheses'][0]
        self.assertEqual(result['contrast_evidence_linkage']['auxiliary_files'][0]['category'], 'auxiliary')
        self.assertEqual(result['contrast_evidence_linkage']['status'], 'eligible_for_semantic_assessment')

    def test_one_attempt_cannot_automatically_form_a_contrast(self):
        claim = {'id': 'engineering-h', 'alignment_group_ids': ['engineering-g'],
                 'transition_ids': ['engineering-t1'], 'evidence_ids': ['R1-X2', 'R1-X2-C1']}
        result = link_ctcd_evidence({'hypotheses': [claim]}, self.comparisons, self.index)
        self.assertEqual(result['hypotheses'][0]['contrast_evidence_linkage']['status'], 'unresolved_hypothesis')

    def test_acquisition_gets_resolvable_comparisons_only_in_ctcd_condition(self):
        with tempfile.TemporaryDirectory(prefix='ctcd-acquisition-test-') as temporary:
            root = Path(temporary)
            for method in ['ctcd', 'multi_summary', 'aligned_summary', 'none']:
                config = configuration(root / method)
                config['limits']['rounds'] = 1
                config['mechanisms'].update(extraction=method, alignment=method in ['ctcd', 'aligned_summary'])
                source = root / (method + '.json')
                write(source, config)
                directory = run_rsi.prepare(source)
                OfflineController(directory).run()
                acquisition = directory / 'rounds/R001/candidates/C01/acquisition'
                payload = read(acquisition / 'inputs/research.json')
                if method != 'ctcd':
                    self.assertNotIn('comparison_evidence', payload)
                    continue
                comparison_path = payload['comparison_evidence']
                index = read(acquisition / 'inputs/evidence_index.json')
                match = [row for row in index['files'] if row['source'] == comparison_path]
                self.assertEqual(len(match), 1)
                self.assertTrue(match[0]['available'])
                comparisons = read(Path(comparison_path))
                claim = payload['knowledge']['hypotheses'][0]
                group = next(row for row in comparisons['comparison_groups']
                             if row['alignment']['id'] in claim['alignment_group_ids'])
                self.assertTrue(group['members'])
                self.assertTrue(comparisons['evidence_catalog'])


if __name__ == '__main__':
    unittest.main()
