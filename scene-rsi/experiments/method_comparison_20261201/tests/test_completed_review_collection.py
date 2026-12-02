"""Offline recovery checks using real evidence and explicitly synthetic file writes."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('recovery', ROOT / 'collect_completed_human_review.py')
recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)
INPUT = ROOT / 'terra/study/runs/F02/evaluation/human_review/input.json'


class CompletedReviewCollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as directory, patch('subprocess.run', side_effect=AssertionError('No process execution')), patch('subprocess.Popen', side_effect=AssertionError('No model execution')):
            cls.real = recovery.prepare_collection(INPUT, Path(directory))

    def test_real_evidence_validates_without_new_execution(self):
        out, feedback, evidence, summary, integration = self.real
        raw = json.loads((out / 'runtime/workspace/feedback.json').read_text())
        self.assertEqual(raw['evaluation_id'], 'evaluation')
        self.assertEqual(raw['capability_version'], 'evaluation-capability')
        self.assertEqual(feedback['status'], 'complete')
        self.assertEqual(summary['validation_errors'], [])
        self.assertEqual(summary['model_requests'], 4)
        self.assertEqual(summary['tool_calls'], 5)
        self.assertEqual(summary['diagnostic_views'], 1)
        self.assertTrue(all(row['delivered'] for row in evidence))
        self.assertTrue(all(row['image_delivered'] for row in evidence if row.get('diagnostic_image') or row['id'] in ['REF', 'BASE']))
        self.assertTrue(all(summary['input_preservation'].values()))
        self.assertEqual(summary['collection_recovery']['new_model_calls'], 0)
        self.assertEqual(feedback, integration['result'])

    def test_live_process_prevents_collection(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = Path(directory)
            (proc / '1234').mkdir()
            (proc / '1234/cmdline').write_bytes(b'python\0/synthetic/runtime\0')
            with self.assertRaises(RuntimeError):
                recovery.process_check(Path('/synthetic/runtime'), {'student_pid': 9999}, proc)

    def test_incomplete_runtime_is_not_collected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery.write(root / 'input.json', {'output_directory': str(root / 'review')})
            recovery.write(root / 'review/runtime/status.json', {'status': 'incomplete', 'exit_code': 143})
            with self.assertRaises(RuntimeError):
                recovery.prepare_collection(root / 'input.json')

    def test_collection_preserves_raw_outputs_errors_and_old_feedback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            out = root / 'arm/study/runs/F02/evaluation/human_review/review'
            raw = out / 'runtime/workspace/feedback.json'
            recovery.write(raw, {'kind': 'engineering_fixture', 'immutable': True})
            (raw.parent / 'evidence').mkdir()
            (raw.parent / 'evidence/fixture.txt').write_text('engineering fixture')
            (raw.parent / 'tool_trace.jsonl').write_text('')
            evaluation = out.parents[1] / 'feedback.json'
            original = {'kind': 'engineering_fixture', 'technical': {'status': 'unchanged'}}
            recovery.write(evaluation, original)
            study = root / 'arm/study/study.json'
            recovery.write(study, {'jobs': {'F02': {'status': 'started', 'errors': [{'stage': 'outer', 'message': '143'}],
                                                   'evaluation_directory': str(out.parents[1])}},
                                   'planned_jobs': [{'id': 'F02', 'status': 'stopped', 'error': '143'}]})
            payload = list(copy.deepcopy(self.real))
            payload[0] = out
            with patch.object(recovery, 'ROOT', root), patch.object(recovery, 'prepare_collection', return_value=payload), patch('subprocess.run', side_effect=AssertionError('No processes')):
                recovery.collect(INPUT, study, 'F02')
                with self.assertRaises(FileExistsError):
                    recovery.collect(INPUT, study, 'F02')
            self.assertEqual(json.loads(raw.read_text()), {'kind': 'engineering_fixture', 'immutable': True})
            updated = json.loads(evaluation.read_text())
            self.assertEqual(updated['technical'], original['technical'])
            saved = json.loads(study.read_text())
            self.assertEqual(saved['jobs']['F02']['status'], 'finished_with_errors')
            self.assertEqual(saved['jobs']['F02']['errors'], [{'stage': 'outer', 'message': '143'}])
            self.assertEqual(saved['planned_jobs'][0]['error'], '143')
            self.assertEqual(saved['planned_jobs'][0]['interruptions'][0]['status'], 'stopped')
            self.assertEqual(json.loads((root / 'versions/V016/recoveries/arm-F02/evaluation-feedback.before.json').read_text()), original)


if __name__ == '__main__':
    unittest.main()
