"""Real failed inputs plus explicitly synthetic execution outcomes; no model or Blender."""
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
import resume_transport_failure as recovery

spec = importlib.util.spec_from_file_location('transport_results', ROOT / 'analysis/collect_results.py')
results = importlib.util.module_from_spec(spec)
spec.loader.exec_module(results)


def read(path):
    return json.loads(Path(path).read_text())


def fixture(root, arm):
    original = ROOT / arm / 'study'
    directory = root / arm / 'study'
    original_record = read(original / 'study.json')
    job = copy.deepcopy(original_record['jobs']['H03'])
    job.update(student_run=str(original / 'runs/H03/student'),
               evaluation_directory=str(original / 'runs/H03/evaluation'))
    for name in ['prior_student_runs', 'prior_evaluation_directories']:
        job.pop(name, None)
    old = directory / 'runs/H03/evaluation'
    source = Path(job['evaluation_directory'])
    names = ['input.json', 'technical.json', 'feedback.json', 'evaluation.json', 'costs.json',
        'human_review/input.json', 'human_review/review/run_summary.json',
        'human_review/review/runtime/status.json', 'visual/session/status.json']
    for session in ['visual/session', 'human_review/review/runtime']:
        names += [session + '/bridge/' + name for name in ['model_requests.jsonl', 'model_errors.jsonl']]
    for name in names:
        if (source / name).is_file():
            target = old / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, target)
    job['evaluation_directory'] = str(old)
    sessions = [str(old / p) for p in ['visual/session', 'human_review/review/runtime']]
    if arm == 'astra':
        student = Path(job['student_run'])
        target = old.parent / 'student'
        for name in ['input.json', 'run.json', 'result.json', 'status.json', 'frozen_view.json',
                     'inputs', 'checkpoint', 'library', 'bridge/model_requests.jsonl',
                     'bridge/model_errors.jsonl', 'capture/trajs.json']:
            src, dst = student / name, target / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
        job['student_run'] = str(target)
        sessions = [str(target)]
    record = {'jobs': {'H03': job}, 'planned_jobs': [{'id': 'H03', 'status': 'finished'}],
        'execution_sessions': sessions}
    recovery.study.write(directory / 'study.json', record)
    recovery.study.write(directory / 'configuration.json', read(original / 'configuration.json'))
    return recovery.study.ComparisonController(directory), old


class TransportContinuationTests(unittest.TestCase):
    def test_actual_transport_budget_and_zero_responses(self):
        astra = recovery.study.ComparisonController(ROOT / 'astra/study')
        astra.record['jobs']['H03'].update(student_run=str(ROOT / 'astra/study/runs/H03/student'),
            evaluation_directory=str(ROOT / 'astra/study/runs/H03/evaluation'))
        student = recovery.plan(astra, 'H03', 'student')
        self.assertEqual(student['prior_transport_attempts'][0]['requests'], 11)
        self.assertEqual(student['prior_transport_attempts'][0]['responses'], 0)
        self.assertEqual((student['remaining_budget']['seconds'], student['remaining_budget']['calls']), (428, 13))
        self.assertFalse(student['request_slots_reset'])
        terra = recovery.study.ComparisonController(ROOT / 'terra/study')
        terra.record['jobs']['H03']['evaluation_directory'] = str(ROOT / 'terra/study/runs/H03/evaluation')
        evaluation = recovery.plan(terra, 'H03', 'evaluation')
        self.assertEqual([v['requests'] for v in evaluation['prior_transport_attempts']], [4, 8])
        self.assertEqual(evaluation['remaining_budget']['visual_seconds'], 265)
        self.assertEqual(evaluation['remaining_human_budget']['seconds'], 352)
        self.assertEqual(evaluation['engineering_extra_request_slots'], {'visual': 4, 'human_review': 8})
        self.assertTrue(evaluation['request_slots_reset'])

    def test_original_student_prepare_frozen_inputs_budget_and_failed_attempt_visible(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            control, old = fixture(root, 'astra')
            previous = Path(control.record['jobs']['H03']['student_run'])
            before = {str(p.relative_to(previous)): p.read_bytes() for p in previous.rglob('*') if p.is_file()}
            config = copy.deepcopy(control.config)

            def finish(job):
                new = Path(job['student_run'])
                inv = read(new / 'inputs/invocation.json')
                self.assertEqual((inv['seconds'], inv['calls']), (428, 13))
                old_prompt = (previous / 'inputs/prompt.txt').read_text()
                expected = old_prompt.replace('900 seconds, with at most 24 model requests',
                                              '428 seconds, with at most 13 model requests')
                self.assertEqual(inv['prompt'], expected)
                self.assertEqual((new / 'inputs/hint.txt').read_bytes(), (previous / 'inputs/hint.txt').read_bytes())
                self.assertEqual((new / 'workspace/initial.blend').read_bytes(),
                                 (previous / 'checkpoint/initial.blend').read_bytes())
                self.assertEqual(read(new / 'inputs/session.json')['model'], 'gpt-6-astra')
                self.assertFalse((new / 'workspace/build.py').exists())
                for src in (previous / 'library').rglob('*'):
                    if src.is_file():
                        self.assertEqual(src.read_bytes(), (new / 'library' / src.relative_to(previous / 'library')).read_bytes())
                recovery.study.write(new / 'status.json', {'status': 'incomplete', 'sdk_status': 'incomplete',
                    'owned_processes_stopped': True, 'engineering_fixture': True})
                job['status'] = 'finished_with_errors'

            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'finish_job', side_effect=finish) as finish_job, \
                 patch('subprocess.run', side_effect=AssertionError('No process')), \
                 patch('subprocess.Popen', side_effect=AssertionError('No model')):
                value = recovery.resume('astra', 'H03', 'student')
            self.assertEqual(finish_job.call_count, 1)
            self.assertEqual(control.config, config)
            self.assertEqual(before, {str(p.relative_to(previous)): p.read_bytes() for p in previous.rglob('*') if p.is_file()})
            self.assertEqual(control.record['jobs']['H03']['prior_student_runs'], [str(previous)])
            self.assertEqual(control.record['jobs']['H03']['prior_evaluation_directories'], [str(old)])
            self.assertEqual(read(control.directory / 'costs.json')['model_calls'], 11)
            collected = results.collect(root)
            run = next(row for row in collected['runs'] if row['arm'] == 'astra' and row['run_id'] == 'H03')
            self.assertEqual(len(run['student_attempts']), 2)
            failed = next(row for row in run['student_attempts'] if not row['current_for_job'])
            self.assertEqual(failed['execution']['calls'], 11)
            self.assertEqual(failed['delivery']['status'], 'missing_files')
            sessions = collected['usage']['sessions']
            self.assertEqual(len({s['directory'] for s in sessions}), len(sessions))
            self.assertEqual(value['status'], 'finished_with_errors')

    def test_evaluation_reuses_real_technical_and_invokes_only_rgb_then_human(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder), 'terra')
            before = {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()}
            launches = []

            def launch(name, argv, calls, seconds):
                launches.append((name, calls, seconds))
                if 'visual' in argv:
                    out = Path(argv[-1])
                    inv = read(out / 'visual/invocation.json')
                    self.assertEqual((inv['calls'], inv['seconds']), (4, 265))
                    self.assertEqual(inv['prompt'], read(ROOT / 'terra/study/runs/H03/evaluation/visual/invocation.json')['prompt'])
                    record = read(out / 'evaluation.json'); record['visual']['status'] = 'attempted'
                    recovery.study.write(out / 'evaluation.json', record)
                else:
                    cfg = read(argv[-1]); out = Path(cfg['output_directory'])
                    self.assertEqual((calls, seconds), (8, 352))
                    self.assertEqual(cfg['budget']['model'], 'gpt-6.1-terra')
                    recovery.study.write(out / 'integration_result.json', {'status': 'partial',
                        'result': {'engineering_fixture': True, 'main_defects': []}})

            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch', side_effect=launch), \
                 patch('subprocess.run', side_effect=AssertionError('No process')), \
                 patch('subprocess.Popen', side_effect=AssertionError('No model')):
                value = recovery.resume('terra', 'H03', 'evaluation')
            self.assertEqual([(x[1], x[2]) for x in launches], [(4, 265), (8, 352)])
            self.assertEqual(before, {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()})
            out = Path(value['output_evaluation'])
            self.assertFalse((out / 'technical').exists())
            self.assertEqual((out / 'technical.json').read_bytes(), (old / 'technical.json').read_bytes())
            feedback = read(out / 'feedback.json')
            self.assertEqual(feedback['evaluator_evidence']['technical'], str(old / 'technical'))
            self.assertEqual(feedback['human_review']['status'], 'partial')
            self.assertEqual(read(control.directory / 'costs.json')['model_calls'], 12)
            self.assertEqual(len(set(control.record['execution_sessions'])), 4)

    def test_stop_during_rgb_propagates_without_starting_human(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder), 'terra')
            with patch.object(recovery.study, 'controller', return_value=control), \
                 patch.object(control, 'launch', side_effect=SystemExit(143)) as launch:
                with self.assertRaises(SystemExit):
                    recovery.resume('terra', 'H03', 'evaluation')
            self.assertEqual(launch.call_count, 1)
            self.assertEqual(control.record['planned_jobs'][0]['status'], 'stopped')
            out = Path(control.record['jobs']['H03']['evaluation_directory'])
            self.assertFalse((out / 'human_review').exists())
            self.assertEqual(read(out / 'continuation.json')['error']['type'], 'SystemExit')

    def test_any_actual_response_prevents_transport_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            control, old = fixture(Path(folder), 'astra')
            student = Path(control.record['jobs']['H03']['student_run'])
            (student / 'bridge/model_responses.jsonl').write_text('{"engineering_fixture":true}\n')
            with self.assertRaisesRegex(ValueError, 'no model response'):
                recovery.plan(control, 'H03', 'student')


if __name__ == '__main__':
    unittest.main()
