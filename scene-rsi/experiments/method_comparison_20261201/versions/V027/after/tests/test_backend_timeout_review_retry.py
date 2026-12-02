"""One blind timeout recovery: real failed inputs, synthetic outcomes, no model calls."""
import copy
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import resume_failed_human_review as recovery
from test_failed_human_review_continuation import fixture, read


def timeout_fixture(root):
    control, old = fixture(root, 'sol', 'N03')
    job = control.record['jobs']['N03']
    job.pop('human_review_continuation', None)
    job.pop('prior_evaluation_directories', None)
    source = ROOT / 'sol/study/runs/N03/evaluation'
    for name in ['human_review/review/feedback.json', 'human_review/review/runtime/workspace/feedback.json',
                 'human_review/review/runtime/bridge/model_responses.jsonl',
                 'human_review/review/runtime/bridge/token_usage.jsonl']:
        target = old / name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, target)
    return control, old


class BackendTimeoutReviewRetryTests(unittest.TestCase):
    def test_real_raw_complete_is_preserved_but_formally_invalid(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = timeout_fixture(Path(folder))
            value = recovery.plan(control, 'N03', True)
            self.assertEqual(value['implementation_version'], 'V027')
            self.assertEqual(value['previous_model_requests'], 5)
            self.assertEqual(value['previous_model_responses'], 3)
            self.assertEqual(value['previous_tool_calls'], 5)
            self.assertEqual(value['original_time_remaining'], 0)
            self.assertEqual(value['additional_engineering_budget']['seconds'], 600)
            self.assertEqual(value['additional_engineering_budget']['model_calls'], 8)
            self.assertTrue(value['previous_validation_errors'])
            self.assertEqual(read(value['previous_raw_feedback'])['status'], 'complete')
            self.assertEqual(read(old / 'human_review/review/feedback.json')['status'], 'failed')
            with self.assertRaises(ValueError):
                recovery.plan(control, 'N03')  # Default V023 mode is not relaxed.

    def test_only_original_inputs_enter_new_evaluator_and_all_failed_costs_remain(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = timeout_fixture(Path(folder))
            before = {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()}
            settings = copy.deepcopy(control.config)

            def launch(name, argv, calls, seconds):
                cfg = read(argv[-1])
                self.assertEqual(set(cfg), {'student_run', 'output_directory', 'library', 'review_family', 'budget'})
                original = read(old / 'human_review/input.json')
                for key in ['student_run', 'library', 'review_family', 'budget']:
                    self.assertEqual(cfg[key], original[key])
                self.assertEqual((calls, seconds), (8, 600))
                self.assertTrue(argv[2].endswith('/analysis/human_review.py'))
                recovery.study.write(Path(cfg['output_directory']) / 'integration_result.json',
                    {'status': 'partial', 'result': {'engineering_fixture': True, 'main_defects': []}})

            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch', side_effect=launch) as launched, \
                 patch('subprocess.run', side_effect=AssertionError('No process')), \
                 patch('subprocess.Popen', side_effect=AssertionError('No model')):
                value = recovery.resume('sol', 'N03', True)
            self.assertEqual(launched.call_count, 1)
            self.assertEqual(control.config, settings)
            self.assertEqual(before, {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()})
            self.assertEqual(read(control.directory / 'costs.json')['model_calls'], 5)
            self.assertEqual(read(control.directory / 'costs.json')['reported_tokens'], 61188)
            self.assertEqual(read(control.directory / 'costs.json')['requests_without_usage'], 2)
            self.assertEqual(value['status'], 'partial')
            self.assertEqual(len(control.record['execution_sessions']), 2)
            with self.assertRaisesRegex(ValueError, 'Only one'):
                recovery.plan(control, 'N03', True)

    def test_already_valid_complete_or_partial_is_not_reassessed(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = timeout_fixture(Path(folder))
            path = old / 'human_review/review/integration_result.json'
            original = read(path)
            for status in ['complete', 'partial']:
                recovery.study.write(path, dict(original, status=status))
                with self.assertRaisesRegex(ValueError, 'formal feedback validation failed'):
                    recovery.plan(control, 'N03', True)

    def test_second_retry_and_existing_attempt_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = timeout_fixture(Path(folder))
            output = old.with_name(old.name + '-human-continued-01')
            output.mkdir()
            with patch.object(recovery.study, 'controller', return_value=control), patch.object(control, 'launch') as launch:
                with self.assertRaises(FileExistsError):
                    recovery.resume('sol', 'N03', True)
            self.assertFalse(launch.called)
            control.record['jobs']['N03']['human_review_continuation'] = str(output / 'continuation.json')
            with self.assertRaisesRegex(ValueError, 'Only one'):
                recovery.plan(control, 'N03', True)

    def test_stop_signal_propagates_and_does_not_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = timeout_fixture(Path(folder))
            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch', side_effect=SystemExit(143)) as launch:
                with self.assertRaises(SystemExit) as stopped:
                    recovery.resume('sol', 'N03', True)
            self.assertEqual(stopped.exception.code, 143)
            self.assertEqual(launch.call_count, 1)
            self.assertEqual(control.record['jobs']['N03']['status'], 'stopped')
            self.assertTrue((old / 'human_review/review/runtime/workspace/feedback.json').is_file())


if __name__ == '__main__':
    unittest.main()
