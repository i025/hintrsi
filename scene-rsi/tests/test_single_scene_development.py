"""Offline contracts for explicitly same-scene development; no research/model calls."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
import pilot_selection
import run_rsi
from run_capability_acquisition import write


class SingleSceneDevelopment(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='single-scene-contract-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        image = self.root / 'reference.png'
        Image.new('RGB', (2, 2), (40, 50, 60)).save(image)
        self.gt = self.root / 'development.blend'
        self.gt.write_text('ENGINEERING FIXTURE ONLY')
        self.config = json.loads((ROOT / 'configs/rsi/capability_full.json').read_text())
        self.config.update(output_directory=str(self.root / 'output'), initial_library=None,
            without_library=True, evidence=[], historical_runs=[], historical_evaluations={}, use_history=False,
            development_gt=[str(self.gt)], gt_roles=['gaps', 'teacher', 'ctcd', 'acquisition', 'gt'],
            development_per_round=True, single_scene_development_validation=True,
            research_focus='Prioritize visible objects and materials; do not assume a specific technique.')
        self.config['mechanisms'].update(gt=True, knowledge_source='joint')
        self.config['limits']['rounds'] = 2
        self.config['tasks'] = {'development': [{'id': 'dev', 'reference_image': str(image)}],
            'selection': [{'id': 'same-scene', 'reference_image': str(image)}], 'final': []}
        self.config['selection_protocol']['mode'] = 'pairwise_model'
        self.config['budgets']['roles']['selection'] = copy.deepcopy(self.config['budgets']['roles']['gaps'])

    def prepare(self):
        source = self.root / 'input.json'
        write(source, self.config)
        return run_rsi.prepare(source)

    def test_same_scene_is_explicit_and_preserves_two_rounds_and_scope(self):
        directory = self.prepare()
        config = run_rsi.read(directory / 'configuration.json')
        self.assertEqual(run_rsi.development_tasks(config, 1), run_rsi.development_tasks(config, 2))
        self.assertIn('same_scene_development_only', run_rsi.read(directory / 'study.json')['validation_scope'])
        self.assertEqual(Path(config['tasks']['development'][0]['reference_image']).read_bytes(),
                         Path(config['tasks']['selection'][0]['reference_image']).read_bytes())

    def test_disallows_implicit_reuse_or_final_overlap_and_nonmatching_selection(self):
        self.config.pop('single_scene_development_validation')
        with self.assertRaises(ValueError):
            self.prepare()
        self.config['single_scene_development_validation'] = True
        self.config['tasks']['final'] = copy.deepcopy(self.config['tasks']['development'])
        with self.assertRaises(ValueError):
            self.prepare()
        self.config['tasks']['final'] = []
        other = self.root / 'other.png'
        Image.new('RGB', (2, 2), (0, 0, 0)).save(other)
        self.config['tasks']['selection'][0]['reference_image'] = str(other)
        with self.assertRaises(ValueError):
            self.prepare()

    def test_focus_and_gt_are_only_mounted_to_explicit_roles(self):
        directory = self.prepare()
        controller = run_rsi.Controller(directory)
        controller.record['rounds'].append({'learning_sources': {}})
        controller.save()
        with patch.object(controller, 'launch'):
            for role in ['gaps', 'teacher', 'ctcd', 'acquisition', 'states']:
                controller.role(directory / 'offline' / role, role, None, {'fixture': True}, [])
                root = directory / 'offline' / role / role
                invocation = run_rsi.read(root / 'input.json')
                self.assertEqual('research_focus' in invocation['inputs'], role != 'states')
                index = run_rsi.read(root / 'inputs/evidence_index.json')
                gt_files = [item for item in index['files'] if item['scope'] == 'development_gt']
                self.assertEqual(bool(gt_files), role != 'states')
                if gt_files:
                    visible = root / gt_files[0]['path'].lstrip('/')
                    self.assertEqual(visible.read_text(), 'ENGINEERING FIXTURE ONLY')
                    mounts = run_rsi.read(root / 'inputs/invocation.json')['session']['readonly_mounts']
                    self.assertIn('/development_gt', [row['target'] for row in mounts])

    def test_one_scene_uses_same_gates_and_default_still_needs_two_tasks(self):
        def side(complete=True):
            return {'evaluation_feedback': {'student': {'delivery': {'required_files_present': complete}},
                'technical': {'reproduction': {'status': 'completed', 'result': {'source_portable_deliverables': True}},
                    'scene': {'status': 'completed', 'result': {'execution': {'exit_code': 0, 'timeout': False}}},
                    'images': {'status': 'completed'}}}}
        pair = {'pair_id': 'P1', 'task': {'task_id': 'same'}, 'parent': side(), 'candidate': side()}
        comparison = {'pairs': [pair]}
        judgment = [{'pair_id': 'P1', 'classification': 'improved', 'overall_non_regression': True}]
        functional = {'verified_checks_passed': True}
        self.assertEqual(pilot_selection.select(comparison, functional, judgment)['decision'], 'insufficient')
        self.assertEqual(pilot_selection.select(comparison, functional, judgment, 1)['decision'], 'accept')
        self.assertEqual(pilot_selection.select(comparison, {'verified_checks_passed': None}, judgment, 1)['decision'], 'insufficient')
        judgment[0]['classification'] = 'unknown'
        self.assertEqual(pilot_selection.select(comparison, functional, judgment, 1)['decision'], 'insufficient')
        judgment[0]['classification'] = 'improved'
        pair['candidate'] = side(False)
        self.assertEqual(pilot_selection.select(comparison, functional, judgment, 1)['decision'], 'reject')


if __name__ == '__main__':
    unittest.main()
