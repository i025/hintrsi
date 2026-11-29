import json
import tempfile
import unittest
from pathlib import Path

from human_aligned_evaluator.adapter import evaluate_job, replay


class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.run = self.root / 'arbitrary-run'
        (self.run / 'inputs').mkdir(parents=True)
        (self.run / 'workspace').mkdir()
        (self.run / 'inputs/reference.png').write_bytes(b'reference')
        (self.run / 'workspace/scene.blend').write_bytes(b'scene')
        self.job = {'job_id': 'job-id', 'student_run': str(self.run),
                    'reference_image': str(self.root / 'do-not-use.png')}
        self.calls = []
        self.feedback = {'schema_version': 1, 'status': 'partial',
                         'main_defects': [{'id': 'D1', 'evidence_ids': ['E1']}],
                         'uncertainties': ['unknown'], 'evidence_index': {'E1': 'evidence/a.json'}}

    def tearDown(self):
        self.temp.cleanup()

    def fake(self, **kwargs):
        self.calls.append(kwargs)
        return self.feedback


    def test_capability_package_declares_provisional_entries(self):
        library = Path(__file__).resolve().parents[1] / 'capability_library'
        manifest = json.loads((library / 'manifest.json').read_text())
        self.assertEqual(manifest['status'], 'provisional')
        self.assertIn('development-derived', manifest['source_type'])
        self.assertEqual(set(manifest['entrypoints']), {'evaluation_knowledge', 'importance_knowledge', 'workflow'})
        for entry in manifest['entrypoints'].values():
            self.assertTrue((library / entry).is_file())

    def test_disabled_by_default_does_not_call_evaluator(self):
        value = evaluate_job(self.job, 'library', 'output', evaluator=self.fake)
        self.assertEqual(value['status'], 'disabled')
        self.assertIsNone(value['feedback'])
        self.assertFalse(self.calls)

    def test_replay_maps_saved_student_assets_and_preserves_feedback(self):
        (self.run / 'workspace/final.png').write_bytes(b'render')
        value = replay(self.job, self.root / 'library', self.root / 'output',
                       {'integration': {'enabled': False}, 'evaluator': {'calls': 3}}, evaluator=self.fake)
        self.assertEqual(value['run_id'], 'job-id')
        self.assertIs(value['feedback'], self.feedback)
        call = self.calls[0]
        self.assertEqual(call['reference_image'], self.run / 'inputs/reference.png')
        self.assertEqual(call['student_blend'], self.run / 'workspace/scene.blend')
        self.assertEqual(call['optional_student_render'], self.run / 'workspace/final.png')
        self.assertEqual(call['config'], {'calls': 3})
        self.assertNotIn('source', call)
        self.assertNotIn('score', value)

    def test_explicit_future_opt_in_and_missing_render(self):
        result = evaluate_job(self.job, 'library', 'output', {'integration': {'enabled': True}}, evaluator=self.fake)
        self.assertIs(result['feedback'], self.feedback)
        self.assertIsNone(self.calls[0]['optional_student_render'])

    def test_missing_scene_is_not_a_success(self):
        (self.run / 'workspace/scene.blend').unlink()
        with self.assertRaises(FileNotFoundError):
            replay(self.job, 'library', 'output', evaluator=self.fake)
        self.assertFalse(self.calls)


if __name__ == '__main__':
    unittest.main()
