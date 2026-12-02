"""Offline method wiring on real historical inputs; outputs are engineering fixtures."""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('method_flow_under_test', ROOT / 'run_comparison.py')
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)
HISTORICAL = ROOT.parent / 'scene-rsi-code-hint-04/terra/study/rounds/H01'


class MethodFlowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        config = flow.rsi.read(ROOT / 'sol/study/configuration.json')
        record = copy.deepcopy(flow.rsi.read(ROOT / 'sol/study/study.json'))
        record.update(jobs={}, research_stages={}, execution_sessions=[])
        record['planned_jobs'] = [{'id': label, 'status': 'not_started'} for label in ['B00', 'F01', 'N01', 'H01']]
        self.control = SimpleNamespace(directory=self.root, config=config, record=record,
            save=lambda: None, observe=lambda: None, launch=lambda *args: None,
            finish_job=lambda job: job.update(status='engineering_fixture_no_execution'))
        shutil.copytree(ROOT / 'prompts', self.root / 'source_snapshot/method_prompts')

    def hint(self, name, filename):
        path = self.root / 'research' / name
        flow.write(path / 'hint_boundary_review.json', {'allowed_for_student': True, 'kind': 'engineering_fixture'})
        output = path / 'session/workspace'
        output.mkdir(parents=True)
        (output / filename).write_text('ENGINEERING FIXTURE ONLY. No research findings.')
        flow.write(output / 'result.json', {'kind': 'engineering_fixture'})

    def historical_job(self, label='B00'):
        evaluation = self.root / ('fixture-evaluation-' + label)
        evaluation.mkdir()
        shutil.copy2(HISTORICAL / 'fixed-evaluation/feedback.json', evaluation / 'feedback.json')
        flow.write(evaluation / 'assistant_visual_review.json', {'kind': 'engineering_fixture_not_visual_judgment'})
        self.control.record['jobs'][label] = {'student_run': str(HISTORICAL / 'fixed-student'),
                                             'evaluation_directory': str(evaluation)}

    def test_b0_fixed_and_hint_are_fresh_but_n_inherits_actual_workspace(self):
        previous_selection = HISTORICAL / 'fixed-student/workspace/round_selection.json'
        original_selection = previous_selection.read_bytes()
        for label in ['B00', 'F01']:
            flow.student(self.control, label)
        initial = flow.rsi.read(self.root / 'runs/B00/student/inputs/invocation.json')
        fixed = flow.rsi.read(self.root / 'runs/F01/student/inputs/invocation.json')
        self.assertEqual(initial['prompt'], fixed['prompt'])
        self.assertFalse(fixed['session']['hint_enabled'])
        self.assertEqual(self.control.record['jobs']['B00']['seed_role'], 'separate_shared_development_seed')
        self.assertTrue(self.control.record['jobs']['F01']['fixed_feedback_not_used_for_learning'])
        self.control.record['jobs']['B00']['student_run'] = str(HISTORICAL / 'fixed-student')
        self.hint('teacher-N01', 'hint.md')
        self.hint('compress-H01', 'hint_compact.md')
        for label in ['N01', 'H01']:
            flow.student(self.control, label)
        n, h = [self.root / 'runs' / label / 'student' for label in ['N01', 'H01']]
        for name in ['build.py', 'scene.blend', 'final.png']:
            self.assertEqual((n / 'workspace' / name).read_bytes(),
                             (HISTORICAL / 'fixed-student/workspace' / name).read_bytes())
            self.assertFalse((h / 'workspace' / name).exists())
        self.assertFalse((n / 'workspace/round_selection.json').exists())
        self.assertFalse((n / 'checkpoint/round_selection.json').exists())
        self.assertEqual(previous_selection.read_bytes(), original_selection)
        for run in [n, h]:
            session = flow.rsi.read(run / 'inputs/session.json')
            self.assertEqual((session['model'], session['reasoning_effort']), ('gpt-6.1-sol', 'low'))
            self.assertEqual(session['round_workflow'], {'maximum_reminders': 2})
            self.assertEqual([row['target'] for row in session['readonly_mounts']], ['/sdk', '/capabilities'])
        self.assertEqual(flow.rsi.read(n / 'inputs/session.json')['hint_injection'], 'user')
        self.assertEqual(flow.rsi.read(h / 'inputs/session.json')['hint_injection'], 'system')
        self.assertEqual(flow.rsi.read(h / 'inputs/session.json')['system_prompt_append_file'], '/inputs/hint.txt')
        self.assertNotIn('Additional guidance:', (h / 'inputs/prompt.txt').read_text())
        legacy = flow.rsi.read(self.root / 'runs/N01/student-input.json')
        legacy.pop('round_workflow')
        legacy['output_directory'] = str(self.root / 'legacy-no-workflow')
        legacy_input = self.root / 'legacy-input.json'
        flow.write(legacy_input, legacy)
        prepared = flow.run_student.prepare(legacy_input)
        self.assertEqual((prepared / 'workspace/round_selection.json').read_bytes(), original_selection)
        self.assertEqual((prepared / 'checkpoint/round_selection.json').read_bytes(), original_selection)

    def test_actual_catalog_and_evidence_guest_files_can_be_resolved(self):
        self.historical_job()
        inputs, evidence, copies, images = flow.source_bundle(self.control, 'B00')
        self.assertTrue(inputs['trajectory_catalog'][0]['executions'])
        self.assertEqual(inputs['trajectory_catalog'][0]['reference_image'],
                         str(HISTORICAL / 'fixed-student/inputs/reference.png'))
        output = flow.stage(self.control, 'review-B00', 'review', inputs, evidence, True, copies, images)
        stage = output.parents[1]
        index = flow.rsi.read(stage / 'inputs/evidence_index.json')
        for source in [HISTORICAL / 'fixed-student/workspace/build.py',
                       HISTORICAL / 'fixed-student/inputs/reference.png',
                       Path(self.control.record['jobs']['B00']['evaluation_directory']) / 'assistant_visual_review.json']:
            row = next(row for row in index['files'] if row['source'] == str(source))
            self.assertEqual((stage / row['path'].lstrip('/')).read_bytes(), source.read_bytes())
        self.assertFalse(any('/runs/F' in row['source'] for row in index['files']))
        self.assertFalse(any('Jstar' in row['source'] for row in index['files']))

    def test_history_is_method_specific_and_compression_does_not_mount_gt(self):
        self.historical_job()
        inputs, evidence, copies, images = flow.source_bundle(self.control, 'B00')
        output = flow.stage(self.control, 'review-B00', 'review', inputs, evidence, True, copies, images)
        flow.write(output / 'result.json', {'kind': 'engineering_fixture', 'corrective_hint': ''})
        for name in ['review-H01', 'teacher-N01']:
            path = self.root / 'research' / name
            flow.write(path / 'session/workspace/result.json', {'kind': 'engineering_fixture', 'id': name})
            flow.write(path / 'input.json', {'evidence': [str(HISTORICAL / 'fixed-student/workspace/build.py')]})
            flow.write(path / 'inputs/evidence_index.json', {'files': [], 'kind': 'engineering_fixture'})
        h, _, _ = flow.history(self.control, 'H', 2)
        n, _, _ = flow.history(self.control, 'N', 2)
        self.assertEqual([row['record'] for row in h], ['/research/history/review-B00.json', '/research/history/review-H01.json'])
        self.assertEqual([row['record'] for row in n], ['/research/history/review-B00.json', '/research/history/teacher-N01.json'])
        output = flow.compress(self.control, 2)
        session = flow.rsi.read(output.parents[1] / 'session/inputs/session.json')
        self.assertFalse(any(row['target'] == '/development_gt' for row in session['readonly_mounts']))
        index = flow.rsi.read(output.parents[1] / 'inputs/evidence_index.json')
        self.assertFalse(any(row['scope'] == 'development_gt' for row in index['files']))
        original = flow.rsi.read(output.parents[1] / 'inputs/history/review-B00-index.json')
        old = next(row for row in original['files'] if row['source'] == str(HISTORICAL / 'fixed-student/workspace/build.py'))
        current = next(row for row in index['files'] if row['source'] == old['source'])
        self.assertTrue((output.parents[1] / current['path'].lstrip('/')).is_file())

    def test_real_session_dispatch_uses_separate_student_cli(self):
        control = flow.rsi.Controller(ROOT / 'sol/study')
        job = {'job_id': 'fixture', 'student_run': '/engineering-fixture/student', 'errors': []}
        with patch.object(control, 'launch') as launch, patch.object(control, 'evaluate_job'):
            control.finish_job(job)
        argv = launch.call_args.args[1]
        self.assertTrue(argv[2].endswith('/harness/run_student.py'))
        self.assertEqual(argv[3:], ['run', '--directory', '/engineering-fixture/student'])
        self.assertEqual(launch.call_args.args[2:], (24, 900))

    def test_absolute_deadline_is_checked_during_controller_monitoring(self):
        control = flow.ComparisonController(ROOT / 'sol/study')
        with patch.object(flow, 'deadline') as deadline, patch.object(flow.rsi.Controller, 'monitor') as parent:
            control.monitor(force_global=True)
            deadline.assert_called_once()
            parent.assert_called_once_with(force_global=True)
        with patch.object(flow, 'deadline', side_effect=SystemExit('engineering_deadline')):
            with patch.object(flow.rsi.Controller, 'monitor') as parent:
                with self.assertRaisesRegex(SystemExit, 'engineering_deadline'):
                    control.monitor()
                parent.assert_not_called()


if __name__ == '__main__':
    unittest.main()
