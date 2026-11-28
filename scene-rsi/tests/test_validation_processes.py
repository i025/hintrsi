"""Real process, original resource-writer and batch-stop checks; no model or Blender calls."""
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
AVAILABLE = importlib.util.find_spec('numpy') is not None
if AVAILABLE:
    import run_candidate_validation as validation


@unittest.skipUnless(AVAILABLE, 'Use the existing scenemosaic analysis environment.')
class IndependentValidationProcesses(unittest.TestCase):
    def setUp(self):
        saved = os.environ.get('SCENE_PROCESS_TEST_RECORDS')
        if saved:
            self.root = Path(saved) / self._testMethodName
            self.root.mkdir(parents=True)
        else:
            temporary = tempfile.TemporaryDirectory(prefix='scene-process-test-')
            self.addCleanup(temporary.cleanup)
            self.root = Path(temporary.name)
        previous = ROOT / 'experiments/capability_improvement/stage_01_verified_review/offline_candidate'
        artifacts = ROOT / 'experiments/experiment_03a_capability_acquisition/runs/A-T01-A3/workspace'
        self.directory = self.root / 'paired'
        self.control = {'events': str(self.root / 'events.jsonl'), 'ready': str(self.root / 'ready.json'),
                        'artifacts': str(artifacts), 'memory_mib': {'student': 96, 'technical': 160, 'visual': 4}}
        self.control_file = self.root / 'fixture_control.json'
        input_file = self.root / 'input.json'
        validation.write(input_file, {'parent_library': str(previous / 'initial/library'),
            'candidate_library': str(previous / 'candidate/library'), 'output_directory': str(self.directory),
            'tasks': [{'id': 'external-process-probe', 'reference_image': str(artifacts / 'reference.png')}],
            'repetitions': 1, 'student_budget': {'seconds': 60, 'calls': 2, 'cpus': [32, 33], 'port': 19875},
            'evaluation': {'items': ['images', 'evidence', 'visual'], 'budget': {'cpus': [32, 33],
                'stage_seconds': 30, 'visual_seconds': 60, 'visual_calls': 2, 'visual_port': 19876}},
            'context': {'kind': 'offline_process_engineering_test', 'not_research': True,
                        'model_services_replaced_with_local_workers': True,
                        'artifacts_copied_not_generated': True, 'new_model_calls': 0, 'blender_executions': 0}})
        validation.prepare(input_file)

    def launch(self):
        validation.write(self.control_file, self.control)
        argv = [sys.executable, '-B', str(ROOT / 'tests/paired_process_fixture.py'), str(self.control_file),
                str(ROOT / 'harness/run_candidate_validation.py'), 'run', '--directory', str(self.directory)]
        validation.write(self.root / 'test_command.json', argv)
        output = (self.root / 'batch.log').open('wb')
        self.addCleanup(output.close)
        process = subprocess.Popen(argv, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
        self.addCleanup(lambda: process.poll() is None and process.terminate())
        return process

    def events(self):
        return [json.loads(line) for line in (self.root / 'events.jsonl').read_text().splitlines()]

    def test_cli_dispatch_and_independent_original_supervisor_costs(self):
        process = self.launch()
        self.assertEqual(process.wait(timeout=30), 0, (self.root / 'batch.log').read_text())
        events = self.events()
        starts = [row for row in events if row['kind'] == 'cli_start']
        self.assertEqual([row['stage'] for row in starts], ['student', 'technical', 'visual'] * 2)
        self.assertEqual(len({row['pid'] for row in starts}), 6)
        self.assertTrue(all(row['pid'] != process.pid for row in starts))
        self.assertTrue(all(row['child_user_cpu_seconds'] == row['child_system_cpu_seconds'] == 0 for row in starts))
        self.assertTrue(all(row['largest_child_rss_kib'] == 0 for row in starts))
        ends = [row for row in events if row['kind'] == 'cli_finished']
        technical_peak = max(row['largest_child_rss_kib'] / 1024 for row in ends if row['stage'] == 'technical')
        result = validation.read(self.directory / 'comparison.json')
        costs = []
        for pair in result['pairs']:
            for name in validation.VERSIONS:
                side = pair[name]
                student = validation.read(Path(side['attempt']['student_run']) / 'status.json')
                visual = validation.read(Path(side['attempt']['evaluation_directory']) / 'visual/session/status.json')
                for kind, state in [('student', student), ('visual', visual)]:
                    self.assertTrue(state['owned_processes_stopped'])
                    self.assertTrue(state['offline_engineering_fixture'])
                    self.assertGreater(state['child_user_cpu_seconds'] + state['child_system_cpu_seconds'], 0)
                    self.assertLess(state['largest_child_rss_mib'], technical_peak)
                    costs.append({'scope': kind, 'child_user_cpu_seconds': state['child_user_cpu_seconds'],
                        'child_system_cpu_seconds': state['child_system_cpu_seconds'],
                        'largest_child_rss_mib': state['largest_child_rss_mib']})
                self.assertIsNone(side['evaluation_feedback']['visual']['result'])
                for stage in ['student', 'technical', 'visual']:
                    command = validation.read(self.directory / 'processes' / side['attempt']['job_id'] / (stage + '_command.json'))
                    self.assertEqual(command[0], sys.executable)
                    self.assertEqual(command[-2:], ['--directory', side['attempt']['student_run'] if stage == 'student' else side['attempt']['evaluation_directory']])
        validation.write(self.root / 'verification.json', {'kind': 'offline_process_engineering_test',
            'distinct_cli_processes': 6, 'all_initial_child_usage_zero': True, 'original_supervisor_costs': costs,
            'technical_probe_peak_child_rss_mib': technical_peak, 'no_previous_technical_rss_in_sdk_records': True,
            'new_model_calls': 0, 'new_student_reconstructions': 0, 'blender_executions': 0})

    def test_single_cli_failure_retains_partial_result_and_continues(self):
        self.control['fail_job'] = 'T001-R01-V1'
        process = self.launch()
        self.assertEqual(process.wait(timeout=30), 0)
        pair = validation.read(self.directory / 'feedback.json')['pairs'][0]
        self.assertEqual(pair['parent']['attempt']['status'], 'finished_with_errors')
        self.assertEqual(pair['parent']['attempt']['errors'][0]['type'], 'CalledProcessError')
        self.assertEqual(pair['parent']['evaluation_feedback']['student']['delivery']['kind'], 'partial')
        self.assertEqual(pair['candidate']['attempt']['status'], 'finished')
        self.assertEqual(pair['candidate']['evaluation_feedback']['student']['delivery']['kind'], 'complete_files_unvalidated')
        parent_exit = validation.read(self.directory / 'processes/T001-R01-V1/student_result.json')['exit_code']
        self.assertEqual(parent_exit, 1)
        validation.write(self.root / 'verification.json', {'kind': 'offline_process_engineering_test',
            'single_cli_exit_code': parent_exit, 'partial_result_retained': True, 'next_student_executed': True,
            'new_model_calls': 0, 'new_student_reconstructions': 0, 'blender_executions': 0})

    def test_technical_cleanup_keeps_stop_when_the_worker_has_just_exited(self):
        checks = validation.evaluation.technical_checks
        worker = Mock(pid=123, returncode=0)
        worker.poll.return_value = None
        worker.wait.side_effect = [SystemExit(143), 0]
        with patch.object(checks.subprocess, 'Popen', return_value=worker), \
             patch.object(checks.os, 'killpg', side_effect=ProcessLookupError):
            with self.assertRaises(SystemExit) as stopped:
                checks.invoke(['offline-fixture-not-executed'], self.root, 'cleanup_probe', '32,33', 30)
        self.assertEqual(stopped.exception.code, 143)
        self.assertEqual(worker.wait.call_count, 2)

    def stop_case(self, stage, signum):
        self.control['pause_stage'] = stage
        process = self.launch()
        ready = self.root / 'ready.json'
        deadline = time.monotonic() + 15
        while not ready.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertTrue(ready.exists(), (self.root / 'batch.log').read_text())
        worker = json.loads(ready.read_text())
        process.send_signal(signum)
        self.assertEqual(process.wait(timeout=20), 128 + signum)
        record = validation.read(self.directory / 'validation.json')
        self.assertEqual(record['stop_signal'], signum)
        self.assertEqual([job['status'] for job in record['jobs']], ['interrupted', 'prepared'])
        result = validation.read(self.directory / 'feedback.json')
        self.assertEqual(result['coverage']['planned_attempts'], 2)
        self.assertIsNone(result['pairs'][0]['candidate']['evaluation_feedback'])
        self.assertFalse((self.directory / 'processes/T001-R01-V2').exists())
        self.assertFalse(Path('/proc/' + str(worker['pid'])).exists())
        starts = [row for row in self.events() if row['kind'] == 'cli_start']
        self.assertTrue(all(not Path('/proc/' + str(row['pid'])).exists() for row in starts))
        if stage != 'technical':
            session = self.directory / 'students/T001-R01-V1' if stage == 'student' else self.directory / 'evaluations/T001-R01-V1/visual/session'
            self.assertTrue(validation.read(session / 'status.json')['owned_processes_stopped'])
        validation.write(self.root / 'verification.json', {'kind': 'offline_process_engineering_test',
            'signal': signum, 'stopped_stage': stage, 'batch_exit_code': process.returncode,
            'active_cli_and_ready_worker_stopped': True, 'next_student_not_started': True,
            'all_planned_attempts_retained': True, 'new_model_calls': 0,
            'new_student_reconstructions': 0, 'blender_executions': 0})

    def test_sigterm_during_student_stops_the_entire_batch(self):
        self.stop_case('student', signal.SIGTERM)

    def test_sigterm_during_technical_evaluation_cleans_its_worker(self):
        self.stop_case('technical', signal.SIGTERM)

    def test_sigint_during_visual_evaluation_stops_the_entire_batch(self):
        self.stop_case('visual', signal.SIGINT)


if __name__ == '__main__':
    unittest.main()
