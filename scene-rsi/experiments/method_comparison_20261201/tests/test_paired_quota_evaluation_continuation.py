"""Actual failed inputs with synthetic dispatch only; no model or Blender calls."""
import copy
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import resume_transport_failure as recovery
from test_failed_human_review_continuation import fixture as human_fixture, read, results


def fixture(root):
    control, old = human_fixture(root)
    source = ROOT / 'astra/study/runs/N03/evaluation'
    for name in ['visual/session/status.json', 'visual/session/bridge/model_requests.jsonl',
                 'visual/session/bridge/model_errors.jsonl']:
        target = old / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, target)
    control.record['execution_sessions'].append(str(old / 'visual/session'))
    control.record['jobs']['N03'].pop('transport_continuation', None)
    control.save()
    return control, old


class PairedQuotaEvaluationContinuationTests(unittest.TestCase):
    def test_real_remaining_budgets_and_missing_rgb(self):
        control = recovery.study.ComparisonController(ROOT / 'astra/study')
        old = ROOT / 'astra/study/runs/N03/evaluation'
        control.record['jobs']['N03']['evaluation_directory'] = str(old)
        before = (control.directory / 'study.json').read_bytes()
        value = recovery.plan(control, 'N03', 'quota-evaluation')
        self.assertEqual((value['remaining_budget']['visual_seconds'], value['remaining_budget']['visual_calls']), (301, 3))
        self.assertEqual((value['remaining_human_budget']['seconds'], value['remaining_human_budget']['model_calls']), (450, 7))
        self.assertEqual([row['requests'] for row in value['prior_transport_attempts']], [1, 1])
        self.assertEqual([row['responses'] for row in value['prior_transport_attempts']], [0, 0])
        self.assertEqual(value['engineering_extra_request_slots'], {'visual': 0, 'human_review': 0})
        self.assertFalse(value['request_slots_reset'])
        self.assertFalse(value['technical_reexecuted'])
        self.assertFalse(value['student_reexecuted'])
        self.assertIsNone(read(old / 'feedback.json')['visual']['result'])
        self.assertEqual((control.directory / 'study.json').read_bytes(), before)

    def test_existing_entries_rgb_then_human_preserve_inputs_costs_and_originals(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder))
            before = {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()}
            settings = copy.deepcopy(control.config)
            original = read(old / 'human_review/input.json')
            launches = []

            def launch(name, argv, calls, seconds):
                launches.append((name, calls, seconds))
                if 'visual' in argv:
                    out = Path(argv[-1])
                    invocation = read(out / 'visual/invocation.json')
                    self.assertEqual((invocation['calls'], invocation['seconds']), (3, 301))
                    self.assertEqual(invocation['prompt'], read(ROOT / 'astra/study/runs/N03/evaluation/visual/invocation.json')['prompt'])
                    record = read(out / 'evaluation.json')
                    record['visual']['status'] = 'attempted'
                    recovery.study.write(out / 'evaluation.json', record)
                    session = out / 'visual/session'
                else:
                    cfg = read(argv[-1])
                    self.assertEqual(set(cfg), {'student_run', 'output_directory', 'library', 'review_family', 'budget'})
                    for key in ['student_run', 'library', 'review_family']:
                        self.assertEqual(cfg[key], original[key])
                    self.assertEqual((calls, seconds), (7, 450))
                    out = Path(cfg['output_directory'])
                    recovery.study.write(out / 'integration_result.json', {'status': 'partial',
                        'result': {'engineering_fixture': True, 'main_defects': []}})
                    session = out / 'runtime'
                bridge = session / 'bridge'
                bridge.mkdir(parents=True, exist_ok=True)
                (bridge / 'model_requests.jsonl').write_text('{"request_id":"fixture","engineering_fixture":true}\n')
                (bridge / 'token_usage.jsonl').write_text('{"request_id":"fixture","usage":{"input_tokens":10,"output_tokens":5},"engineering_fixture":true}\n')

            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch', side_effect=launch), \
                 patch('subprocess.run', side_effect=AssertionError('No process')), \
                 patch('subprocess.Popen', side_effect=AssertionError('No model')):
                value = recovery.resume('astra', 'N03', 'quota-evaluation')
            self.assertEqual([(row[1], row[2]) for row in launches], [(3, 301), (7, 450)])
            self.assertEqual(control.config, settings)
            self.assertEqual(before, {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()})
            out = Path(value['output_evaluation'])
            self.assertEqual(out.name, 'evaluation-continued-01')
            self.assertFalse((out / 'technical').exists())
            self.assertEqual((out / 'technical.json').read_bytes(), (old / 'technical.json').read_bytes())
            self.assertEqual((out / 'assistant_visual_review.json').read_bytes(), (old / 'assistant_visual_review.json').read_bytes())
            feedback = read(out / 'feedback.json')
            self.assertIsNone(feedback['visual']['result'])
            self.assertEqual(feedback['evaluator_evidence']['technical'], str(old / 'technical'))
            self.assertEqual(feedback['human_review']['status'], 'partial')
            self.assertEqual(control.record['jobs']['N03']['prior_evaluation_directories'], [str(old)])
            self.assertEqual(len(control.record['execution_sessions']), 4)
            self.assertEqual(len(set(control.record['execution_sessions'])), 4)
            costs = read(control.directory / 'costs.json')
            self.assertEqual((costs['model_calls'], costs['reported_tokens'], costs['requests_without_usage']), (4, 30, 2))
            collected = results.evaluation(out, out)
            self.assertEqual(collected['rgb_session']['directory'], str(out / 'visual/session'))
            self.assertEqual(collected['human_session']['directory'], str(out / 'human_review/review/runtime'))

    def test_any_response_or_exhausted_requests_prevents_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder))
            responses = old / 'visual/session/bridge/model_responses.jsonl'
            responses.write_text('{"engineering_fixture":true}\n')
            with self.assertRaisesRegex(ValueError, 'no model response'):
                recovery.plan(control, 'N03', 'quota-evaluation')
            responses.unlink()
            config = read(old / 'input.json')
            config['budget']['visual_calls'] = 1
            recovery.study.write(old / 'input.json', config)
            with self.assertRaisesRegex(ValueError, 'No original evaluation request'):
                recovery.plan(control, 'N03', 'quota-evaluation')

    def test_existing_continuation_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder))
            out = old.with_name('evaluation-continued-01')
            out.mkdir()
            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch') as launch:
                with self.assertRaises(FileExistsError):
                    recovery.resume('astra', 'N03', 'quota-evaluation')
            launch.assert_not_called()

    def test_system_stop_propagates_before_human_dispatch(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder))
            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch', side_effect=SystemExit(143)) as launch:
                with self.assertRaises(SystemExit):
                    recovery.resume('astra', 'N03', 'quota-evaluation')
            self.assertEqual(launch.call_count, 1)
            self.assertEqual(control.record['planned_jobs'][0]['status'], 'stopped')
            out = Path(control.record['jobs']['N03']['evaluation_directory'])
            self.assertFalse((out / 'human_review').exists())
            self.assertEqual(read(out / 'continuation.json')['error']['type'], 'SystemExit')


if __name__ == '__main__':
    unittest.main()
