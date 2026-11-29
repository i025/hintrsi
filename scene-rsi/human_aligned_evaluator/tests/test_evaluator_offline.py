"""Offline contract tests; simulated events and images are not research results."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from human_aligned_evaluator.evaluator import evaluate, validate


class EvaluationContract(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ref = self.root / 'reference.png'; self.ref.write_bytes(b'fixture-reference')
        self.scene = self.root / 'student.blend'; self.scene.write_bytes(b'fixture-scene')
        self.render = self.root / 'render.png'; self.render.write_bytes(b'fixture-render')
        self.library = self.root / 'library'; self.library.mkdir()
        (self.library / 'knowledge.md').write_text('General fixture')
        (self.library / 'manifest.json').write_text(json.dumps({'version': 'test', 'status': 'provisional', 'entrypoints': {'evaluation_knowledge': 'knowledge.md'}}))
        self.config = {'calls': 2, 'seconds': 15, 'cpus': [0], 'max_diagnostic_views': 1}
        self.raw = {'main_defects': [], 'additional_observations': [], 'technical_findings': [],
                    'coverage': {'checked': ['scene overview'], 'not_checked': ['hidden structure']}, 'uncertainties': []}
        self.sdk_status = 'completed'
        self.record_scene = True

    def tearDown(self):
        self.temp.cleanup()

    def execute_simulated(self, **kwargs):
        session = Path(kwargs['directory']); work = session / 'workspace'; evidence = work / 'evidence'
        evidence.mkdir(parents=True)
        if self.record_scene:
            (evidence / 'overview.json').write_text(json.dumps({'status': 'ok', 'operation': 'inspect_scene'}))
        (evidence / 'view.png').write_bytes(b'synthetic-image')
        (work / 'feedback.raw.json').write_text(json.dumps(self.raw))
        (session / 'status.json').write_text(json.dumps({'status': self.sdk_status}))
        capture = session / 'capture'; capture.mkdir()
        events = [ {'message': {'content': [{'id':'call-2', 'name':'Bash', 'input': {'command':'python3 /evaluator/blender_tools.py --output /app/evidence/overview.json inspect_scene'}}]}},
                   {'message': {'content': [{'tool_use_id':'call-2', 'content':'ok', 'is_error':False}]}},
                   {'message': {'content': [{'id':'call-1', 'name':'Read', 'input': {'file_path':'/app/evidence/view.png'}}]}},
                   {'message': {'content': [{'tool_use_id':'call-1', 'content':'synthetic image', 'is_error':False}]}} ]
        (capture / 'trajs.json').write_text(json.dumps({'trajectories': {'main_agent': '\n'.join(json.dumps(e) for e in events)}}))
        attachment = session / 'bridge/request-1'; attachment.mkdir(parents=True)
        (session / 'bridge/model_requests.jsonl').write_text(json.dumps({'request': {'messages':[{'role':'tool','tool_call_id':'call-2'}, {'role':'tool','tool_call_id':'call-1'}]}}) + '\n')
        image = attachment / 'image_1.png'; image.write_bytes(b'synthetic-image')
        (attachment / 'image_attachments.json').write_text(json.dumps([{'attachment_index': 1, 'path':str(image), 'media_type': 'image/png', 'associations': [{'tool_call_id':'call-1'}]}]))

    def run_case(self, name='out'):
        with patch('human_aligned_evaluator.evaluator.execute', side_effect=self.execute_simulated):
            result = evaluate(self.ref, self.scene, self.library, self.root / name, self.config, self.render)
        summary = json.loads((self.root / name / 'run_summary.json').read_text())
        return result, summary

    def defect(self, evidence):
        return {'id':'d1', 'object_ids':[], 'object_description':'fixture', 'relation':None,
                'problem':'hypothetical test observation', 'expected_state':None,
                'severity':'unknown', 'priority':None, 'importance_reason':'test',
                'confidence':'unknown', 'visibility_scope':'main_view',
                'evidence_ids':[evidence], 'possible_causes':[], 'uncertainty':'unknown'}

    def test_complete_with_empty_defects_does_not_claim_flawless(self):
        result, summary = self.run_case()
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['main_defects'], [])
        self.assertTrue(summary['scene_input_unchanged'])
        self.assertTrue(summary['capability_input_unchanged'])
        self.assertEqual(summary['diagnostic_images_forwarded'][0]['read_tool_call_id'], 'call-1')
        self.assertIn('does not establish', (self.root / 'out/report.md').read_text())

    def test_unknown_evidence_is_not_published(self):
        self.raw['main_defects'] = [self.defect('evidence/missing.png')]
        result, summary = self.run_case()
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['main_defects'], [])
        self.assertTrue(summary['validation_errors'])
        self.assertTrue((self.root / 'out/session/workspace/feedback.raw.json').is_file())

    def test_invalid_schema_is_partial(self):
        self.raw = {'main_defects': 'not a list'}
        result, _ = self.run_case()
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['main_defects'], [])

    def test_missing_inspection_and_incomplete_sdk_are_partial(self):
        self.record_scene = False
        result, _ = self.run_case('missing-inspection')
        self.assertEqual(result['status'], 'partial')
        self.record_scene = True; self.sdk_status = 'incomplete'
        result, _ = self.run_case('interrupted')
        self.assertEqual(result['status'], 'partial')

    def test_failed_tool_is_partial(self):
        original = self.execute_simulated
        def failing(**kwargs):
            original(**kwargs)
            p = Path(kwargs['directory']) / 'workspace/evidence/render.json'
            p.write_text(json.dumps({'operation':'render_view', 'status':'error', 'error':'timeout'}))
        with patch('human_aligned_evaluator.evaluator.execute', side_effect=failing):
            result = evaluate(self.ref, self.scene, self.library, self.root / 'tool-error', self.config, self.render)
        self.assertEqual(result['status'], 'partial')

    def test_library_cannot_be_output(self):
        with self.assertRaises(ValueError):
            evaluate(self.ref, self.scene, self.library, self.library / 'output', self.config, self.render)
        self.assertFalse((self.library / 'output').exists())

    def test_unforwarded_image_is_not_accepted(self):
        self.raw['main_defects'] = [self.defect('evidence/unread.png')]
        original = self.execute_simulated
        def unread(**kwargs):
            original(**kwargs)
            (Path(kwargs['directory']) / 'workspace/evidence/unread.png').write_bytes(b'unread')
        with patch('human_aligned_evaluator.evaluator.execute', side_effect=unread):
            result = evaluate(self.ref, self.scene, self.library, self.root / 'unread', self.config, self.render)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['main_defects'], [])

    def test_missing_input_and_budget_failure_are_explicit(self):
        self.ref.unlink()
        result = evaluate(self.ref, self.scene, self.library, self.root / 'missing', self.config, self.render)
        self.assertEqual(result['status'], 'failed')
        self.assertTrue((self.root / 'missing/error.txt').exists())
        self.config['calls'] = 13
        result = evaluate(self.ref, self.scene, self.library, self.root / 'budget', self.config, self.render)
        self.assertEqual(result['status'], 'failed')

    def test_invalid_evidence_type_is_not_an_exception(self):
        self.raw['main_defects'] = [self.defect({'bad': 'id'})]
        self.assertTrue(validate(self.raw, []))
        result, _ = self.run_case()
        self.assertEqual(result['status'], 'partial')


if __name__ == '__main__':
    unittest.main()
