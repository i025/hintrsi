"""Offline evidence-boundary checks with synthetic paths and attempts."""
import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
import run_rsi as rsi

spec = importlib.util.spec_from_file_location('checked_contrast', ROOT / 'harness/contrast_evidence.py')
contrast = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contrast)

class CTCDAuxiliaryLibrary(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='ctcd-library-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.seed = self.root / 'seed/library'
        self.workspace = self.root / 'session/workspace/library'
        self.seed.mkdir(parents=True)
        self.workspace.mkdir(parents=True)
        for directory in [self.seed, self.workspace]:
            (directory / 'SKILL.md').write_text('initial public library')
        (self.seed / 'not_cited.txt').write_text('unrelated')
        self.paths = [self.root / 'execution1.json', self.root / 'execution2.json']
        for path in self.paths:
            path.write_text('recorded execution')
        self.index = {'files': [{'source': str(p), 'path': '/evidence/' + p.name, 'available': True}
                                for p in self.paths]}
        attempts = [{'trajectory_id': 'R1', 'execution_id': f'X{i}', 'transition_id': f'T{i}',
                     'execution': {'id': f'X{i}', 'source_versions': []}, 'scene_states': []}
                    for i in (1, 2)]
        self.comparisons = {'comparison_groups': [{'alignment': {'id': 'G'},
            'evidence_linkage': {'status': 'eligible_for_semantic_assessment'},
            'members': [{'transition': {'id': f'T{i}'}} for i in (1, 2)], 'attempts': attempts}],
            'evidence_catalog': [{'id': f'X{i}', 'trajectory_id': 'R1', 'available': True,
                                  'path': str(self.paths[i-1])} for i in (1, 2)],
            'trajectory_roots': {}}
        self.output = {'hypotheses': [{'id': 'H', 'alignment_group_ids': ['G'],
            'transition_ids': ['T1', 'T2'], 'evidence_ids': ['X1', 'X2'],
            'auxiliary_evidence': [{'path': '/app/library/SKILL.md', 'reason': 'Initial inherited context'}]}]}

    def test_only_cited_initial_file_and_auxiliary_status(self):
        sources = rsi.library_evidence_index(self.root, self.index, self.output)
        self.assertEqual(sources, [str(self.seed / 'SKILL.md')])
        result = contrast.link_ctcd_evidence(self.output, self.comparisons, self.index)['hypotheses'][0]['contrast_evidence_linkage']
        self.assertEqual(result['status'], 'eligible_for_semantic_assessment')
        extra = result['auxiliary_files'][0]
        self.assertEqual(extra['category'], 'auxiliary')
        self.assertEqual(extra['scope'], 'current_library_initial_snapshot')
        self.assertEqual(extra['snapshot_time'], 'prepared_before_ctcd_session')
        self.assertTrue(extra['workspace_matches_at_collection'])
        self.assertEqual(extra['source'], str(self.seed / 'SKILL.md'))

    def test_workspace_writes_and_gt_do_not_enter_index(self):
        (self.workspace / 'SKILL.md').write_text('changed GT-derived output')
        (self.workspace / 'secret.txt').write_text('GT-derived content')
        case = copy.deepcopy(self.output)
        case['hypotheses'][0]['auxiliary_evidence'] += [
            {'path': '/app/library/secret.txt', 'reason': 'test'},
            {'path': '/development_gt/001/scene.blend', 'reason': 'test'}]
        self.assertEqual(rsi.library_evidence_index(self.root, self.index, case), [])
        linked = contrast.link_ctcd_evidence(case, self.comparisons, self.index)['hypotheses'][0]['contrast_evidence_linkage']
        self.assertEqual(linked['status'], 'unresolved_hypothesis')
        self.assertTrue(all(item['category'] == 'invalid' for item in linked['auxiliary_files']))

    def test_initial_library_never_substitutes_for_two_attempts(self):
        case = copy.deepcopy(self.output)
        case['hypotheses'][0]['transition_ids'] = ['T1']
        case['hypotheses'][0]['evidence_ids'] = ['X1']
        rsi.library_evidence_index(self.root, self.index, case)
        linked = contrast.link_ctcd_evidence(case, self.comparisons, self.index)['hypotheses'][0]['contrast_evidence_linkage']
        self.assertEqual(linked['status'], 'unresolved_hypothesis')
        self.assertTrue(any('two' in item for item in linked['uncertainties']))

    def test_traversal_and_symlink_paths_not_authorized(self):
        (self.seed / 'link').symlink_to(self.paths[0])
        (self.workspace / 'link').symlink_to(self.paths[0])
        case = {'hypotheses': [{'auxiliary_evidence': [
            {'path': '/app/library/../secret'}, {'path': '/app/library/link'}]}]}
        self.assertEqual(rsi.library_evidence_index(self.root, self.index, case), [])

if __name__ == '__main__':
    unittest.main()
