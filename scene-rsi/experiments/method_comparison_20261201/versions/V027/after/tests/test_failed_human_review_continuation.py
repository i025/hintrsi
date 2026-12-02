"""Offline continuation checks; mocked model records are engineering fixtures only."""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import resume_failed_human_review as recovery

spec = importlib.util.spec_from_file_location('comparison_results', ROOT / 'analysis/collect_results.py')
results = importlib.util.module_from_spec(spec)
spec.loader.exec_module(results)


def read(path):
    return json.loads(Path(path).read_text())


def fixture(root, arm='astra', label='N03'):
    original = ROOT / arm / 'study'
    directory = root / arm / 'study'
    old = directory / 'runs' / label / 'evaluation'
    source = original / 'runs' / label / 'evaluation'
    names = recovery.COPIED_RECORDS + ['feedback.json', 'human_review/input.json',
        'human_review/review/run_summary.json', 'human_review/review/integration_result.json',
        'human_review/review/runtime/status.json', 'human_review/review/runtime/bridge/model_requests.jsonl',
        'human_review/review/runtime/bridge/model_errors.jsonl']
    for name in names:
        if (source / name).is_file():
            target = old / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, target)
    record = read(original / 'study.json')
    job = copy.deepcopy(record['jobs'][label])
    job['evaluation_directory'] = str(old)
    job.pop('human_review_continuation', None)
    job.pop('prior_evaluation_directories', None)
    record = {'jobs': {label: job}, 'planned_jobs': [copy.deepcopy(next(row for row in
        record['planned_jobs'] if row['id'] == label))],
        'execution_sessions': [str(old / 'human_review/review/runtime')]}
    recovery.study.write(directory / 'study.json', record)
    recovery.study.write(directory / 'configuration.json', read(original / 'configuration.json'))
    return recovery.study.ComparisonController(directory), old


class FailedHumanReviewContinuationTests(unittest.TestCase):
    def test_real_plans_keep_model_and_actual_remaining_budgets(self):
        for arm, label, seconds in [('astra', 'N03', 450), ('sol', 'F03', 444)]:
            control = recovery.study.ComparisonController(ROOT / arm / 'study')
            control.record['jobs'][label]['evaluation_directory'] = str(ROOT / arm / 'study/runs' / label / 'evaluation')
            before = (control.directory / 'study.json').read_bytes()
            value = recovery.plan(control, label)
            self.assertEqual(value['previous_model_requests'], 1)
            self.assertEqual(value['previous_model_responses'], 0)
            self.assertEqual(value['remaining_budget']['seconds'], seconds)
            self.assertEqual(value['remaining_budget']['model_calls'], 7)
            for key in ['model', 'reasoning_effort', 'cpu_affinity', 'threads', 'max_extra_views']:
                self.assertEqual(value['remaining_budget'][key], value['original_budget'][key])
            self.assertEqual((control.directory / 'study.json').read_bytes(), before)

    def test_original_human_entry_new_output_and_exact_session_costs(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder))
            before = {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()}
            original_config = copy.deepcopy(control.config)
            launches = []

            def launch(name, argv, calls, seconds):
                launches.append((name, argv, calls, seconds))
                self.assertTrue(argv[2].endswith('/analysis/human_review.py'))
                cfg = read(argv[-1])
                self.assertEqual((calls, seconds), (7, 450))
                self.assertEqual(cfg['budget']['model_calls'], 7)
                self.assertEqual(cfg['budget']['seconds'], 450)
                out = Path(cfg['output_directory'])
                recovery.study.write(out / 'integration_result.json', {'status': 'complete',
                    'result': {'main_defects': [], 'engineering_fixture': True},
                    'evidence_index': str(out / 'evidence_index.json')})
                bridge = out / 'runtime/bridge'
                bridge.mkdir(parents=True)
                (bridge / 'model_requests.jsonl').write_text(''.join(json.dumps({'request_id': str(i),
                    'engineering_fixture': True}) + '\n' for i in range(2)))
                (bridge / 'token_usage.jsonl').write_text(''.join(json.dumps({'request_id': str(i),
                    'usage': {'input_tokens': 10, 'output_tokens': 5}, 'engineering_fixture': True}) + '\n'
                    for i in range(2)))

            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch', side_effect=launch), \
                 patch('subprocess.run', side_effect=AssertionError('No real process')), \
                 patch('subprocess.Popen', side_effect=AssertionError('No model process')):
                value = recovery.resume('astra', 'N03')
            self.assertEqual(len(launches), 1)
            self.assertEqual(control.config, original_config)
            self.assertEqual(before, {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()})
            new = Path(value['output_directory'])
            self.assertEqual(read(new / 'feedback.json')['technical'], read(old / 'feedback.json')['technical'])
            self.assertEqual(read(new / 'feedback.json')['visual'], read(old / 'feedback.json')['visual'])
            self.assertEqual(read(new / 'feedback.json')['human_review']['status'], 'complete')
            self.assertFalse((new / 'visual').exists())
            self.assertFalse((new / 'technical').exists())
            self.assertEqual(control.record['jobs']['N03']['prior_evaluation_directories'], [str(old)])
            self.assertEqual(len(control.record['execution_sessions']), 2)
            self.assertEqual(len(set(control.record['execution_sessions'])), 2)
            costs = read(control.directory / 'costs.json')
            self.assertEqual(costs['model_calls'], 3)
            self.assertEqual(costs['reported_tokens'], 30)
            self.assertEqual(costs['requests_without_usage'], 1)
            current = results.evaluation(new, new)
            self.assertEqual(current['rgb_session']['directory'], str(old / 'visual/session'))
            self.assertEqual(current['human_session']['directory'], str(new / 'human_review/review/runtime'))
            self.assertEqual(current['human_review_status'], 'complete')

    def test_batch_stop_is_preserved_and_propagated(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder))
            before = (old / 'feedback.json').read_bytes()
            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch', side_effect=SystemExit(143)) as launch:
                with self.assertRaises(SystemExit) as caught:
                    recovery.resume('astra', 'N03')
            self.assertEqual(caught.exception.code, 143)
            self.assertEqual(launch.call_count, 1)
            self.assertEqual(control.record['planned_jobs'][0]['status'], 'stopped')
            self.assertEqual((old / 'feedback.json').read_bytes(), before)
            new = Path(control.record['jobs']['N03']['evaluation_directory'])
            self.assertEqual(read(new / 'continuation.json')['error']['type'], 'SystemExit')

    def test_remaining_failure_is_not_success_or_a_silent_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder))
            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch', side_effect=RuntimeError('engineering fixture')) as launch:
                value = recovery.resume('astra', 'N03')
            self.assertEqual(launch.call_count, 1)
            self.assertEqual(value['status'], 'unavailable')
            self.assertEqual(control.record['jobs']['N03']['status'], 'finished_with_errors')
            self.assertEqual(control.record['jobs']['N03']['errors'][0]['stage'], 'human_review')

    def test_observed_or_exhausted_reviews_are_not_restarted(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder))
            summary_path = old / 'human_review/review/run_summary.json'
            summary = read(summary_path)
            summary['elapsed_seconds'] = 600
            recovery.study.write(summary_path, summary)
            with self.assertRaisesRegex(ValueError, 'No original'):
                recovery.plan(control, 'N03')
            summary['elapsed_seconds'] = 100
            summary['tool_calls'] = 1
            recovery.study.write(summary_path, summary)
            with self.assertRaisesRegex(ValueError, 'no response or inspection'):
                recovery.plan(control, 'N03')


if __name__ == '__main__':
    unittest.main()
