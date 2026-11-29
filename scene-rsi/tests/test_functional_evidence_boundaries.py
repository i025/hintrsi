"""Offline engineering fixtures; no model or claimed research discovery."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))
from run_research_agent import verify_execution
from rsi_evidence import capability_ledger


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


class FunctionalEvidence(unittest.TestCase):
    def test_executable_entry_and_changed_files_are_distinct_from_command_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = root / 'parent'
            parent.mkdir()
            (parent / 'sample.py').write_text('def work(): return 0\n')
            for folder in [root / 'seed/library', root / 'session/workspace/library']:
                folder.mkdir(parents=True)
                (folder / 'sample.py').write_text('def work(): return 1\n')
            (root / 'session/workspace/check.py').write_text('assert work() == 1\n')
            write(root / 'inputs/research.json', {'parent_library': str(parent), 'representation': 'executable'})
            probe = ROOT / 'analysis/trace_capability_calls.py'
            script = "import runpy\nrunpy.run_path(%r)\nexec(compile('def work(): return 1\\nwork()', '/app/library/sample.py', 'exec'))\nprint('PASS')\n" % str(probe)
            observed = subprocess.check_output([sys.executable, '-c', script], text=True)
            command = 'blender --python /inspection/trace_capability_calls.py --python /app/check.py'
            events = [{'message': {'content': [{'id': 'call-1', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'call-1', 'content': observed, 'is_error': False}],
                                   'tool_use_result': {'stdout': observed}}}]
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            capture = root / 'session/capture/blender_1'
            write(capture / 'command.json', {'argv': ['--python', '/inspection/trace_capability_calls.py',
                                                       '--python', '/app/check.py'], 'cwd': '/app'})
            write(capture / 'result.json', {'exit_code': 0})
            (capture / 'code').mkdir()
            (capture / 'code/check.py').write_text('assert work() == 1\n')
            (capture / 'stdout.log').write_text(observed)
            (capture / 'stderr.log').write_text('')
            claim = {'checks_passed': True, 'public_content_eligible': True, 'changed_capability_ids': ['sample'],
                'checks': [{'kind': 'functional', 'scope': 'new_or_modified', 'representation': 'executable',
                    'status': 'passed', 'capability_id': 'sample', 'changed_files': ['sample.py'],
                    'target_entry': {'module': 'sample.py', 'function': 'work'}, 'test_source': '/app/check.py',
                    'inputs': {'example': 1}, 'observed_output': 'PASS', 'assertion': 'output is one',
                    'tool_use_ids': ['call-1'], 'command': command, 'result_excerpt': 'PASS'}]}
            regression = copy.deepcopy(claim['checks'][0])
            regression['scope'] = 'regression'
            regression['capability_id'] = 'separate-old-capability'
            claim['regression_checks'] = [regression]
            result = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            self.assertTrue(result['verified_checks_passed'])
            self.assertEqual(result['checks'][0]['capability_execution_status'], 'recorded_entry')
            wrong = copy.deepcopy(claim)
            wrong['checks'][0]['target_entry']['function'] = 'other'
            self.assertIsNone(verify_execution(root / 'session', wrong, 'functional_validation')['verified_checks_passed'])
            wrong = copy.deepcopy(claim)
            wrong['checks'][0]['scope'] = 'regression'
            self.assertIsNone(verify_execution(root / 'session', wrong, 'functional_validation')['verified_checks_passed'])
            wrong = copy.deepcopy(claim)
            wrong['checks'][0]['changed_files'] = ['old.py']
            self.assertIsNone(verify_execution(root / 'session', wrong, 'functional_validation')['verified_checks_passed'])
            wrong = copy.deepcopy(claim)
            wrong['checks'][0]['representation'] = 'workflow'
            self.assertIsNone(verify_execution(root / 'session', wrong, 'functional_validation')['verified_checks_passed'])
            wrong = copy.deepcopy(claim)
            wrong['regression_checks'] = []
            self.assertIsNone(verify_execution(root / 'session', wrong, 'functional_validation')['verified_checks_passed'])
            wrong = copy.deepcopy(claim)
            wrong['regression_checks'][0]['capability_id'] = 'sample'
            self.assertIsNone(verify_execution(root / 'session', wrong, 'functional_validation')['verified_checks_passed'])
            self.assertNotIn('transfer', result['checks'][0]['capability_execution_status'])

            # A revised test script can succeed without treating its earlier bug as a candidate failure.
            corrected = copy.deepcopy(claim)
            corrected['regression_checks'].append({'status': 'failed', 'failure_origin': 'test_script', 'superseded_by': 'test-v2'})
            self.assertTrue(verify_execution(root / 'session', corrected, 'functional_validation')['verified_checks_passed'])
            corrected['regression_checks'][-1]['failure_origin'] = 'candidate'
            corrected['regression_checks'][-1].pop('superseded_by')
            self.assertFalse(verify_execution(root / 'session', corrected, 'functional_validation')['verified_checks_passed'])
            shutil.rmtree(capture)
            result = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            self.assertIsNone(result['verified_checks_passed'])
            self.assertEqual(result['checks'][0]['capability_execution_status'], 'unknown')

    def test_text_workflow_is_checked_without_a_python_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = root / 'parent'
            parent.mkdir()
            (parent / 'SKILL.md').write_text('old')
            for folder in [root / 'seed/library', root / 'session/workspace/library']:
                folder.mkdir(parents=True)
                (folder / 'SKILL.md').write_text('changed')
            (root / 'session/workspace/check.py').write_text('print("PASS")')
            write(root / 'inputs/research.json', {'parent_library': None, 'representation': 'executable'})
            command = 'python3 /app/check.py'
            events = [{'message': {'content': [{'id': 'text-1', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'text-1', 'content': 'PASS', 'is_error': False}]}}]
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            claim = {'checks_passed': True, 'public_content_eligible': True, 'changed_capability_ids': ['workflow'],
                'checks': [{'kind': 'functional', 'scope': 'new_or_modified', 'representation': 'workflow',
                    'status': 'passed', 'capability_id': 'workflow', 'changed_files': ['SKILL.md'],
                    'test_source': '/app/check.py', 'inputs': {}, 'observed_output': 'PASS', 'assertion': 'observed',
                    'tool_use_ids': ['text-1'], 'command': command, 'result_excerpt': 'PASS'}]}
            result = verify_execution(root / 'session', claim, 'functional_validation')
            self.assertTrue(result['verified_checks_passed'])
            self.assertEqual(result['checks'][0]['capability_execution_status'], 'unknown')
            self.assertEqual(result['regression_status'], 'not_applicable_no_parent')
            write(root / 'inputs/research.json', {'parent_library': str(parent), 'representation': 'executable'})
            result = verify_execution(root / 'session', claim, 'functional_validation')
            self.assertIsNone(result['verified_checks_passed'])
            self.assertEqual(result['regression_status'], 'unknown_or_failed')

    def test_real_history_is_organized_without_claiming_runtime_or_transfer(self):
        base = ROOT / 'experiments/autonomous_research_resume_20261129/a3_rsi'
        path = base / 'rounds/R002/candidates/C01/paired_validation/comparison.json'
        if not path.exists():
            self.skipTest('Historical experiment is not included in this checkout')
        comparison = json.loads(path.read_text())
        ledger = capability_ledger(base / 'versions/V000/library', {}, {}, comparison)
        self.assertEqual(len(ledger['adoption_evidence']), 2)
        for row in ledger['adoption_evidence']:
            self.assertTrue(row['skill_in_prompt'])
            self.assertIsNotNone(row['actual_executions'])
            self.assertIsNone(row['runtime_calls'])
            self.assertIsNone(row['causal_transfer_benefit'])
            self.assertTrue(Path(row['static_calls_evidence']).exists())

    def test_removed_capability_needs_separate_behavior_check_not_deleted_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = root / 'parent'
            parent.mkdir()
            (parent / 'SKILL.md').write_text('retained')
            (parent / 'old.py').write_text('def old(): return 1')
            for folder in [root / 'seed/library', root / 'session/workspace/library']:
                folder.mkdir(parents=True)
                (folder / 'SKILL.md').write_text('retained')
            (root / 'session/workspace/check.py').write_text('print("PASS")')
            write(root / 'inputs/research.json', {'parent_library': str(parent), 'representation': 'executable'})
            command = 'python3 /app/check.py'
            events = [{'message': {'content': [{'id': 'remove-1', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'remove-1', 'content': 'PASS', 'is_error': False}]}}]
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            check = {'kind': 'functional', 'scope': 'removal', 'representation': 'workflow',
                'status': 'passed', 'capability_id': 'old', 'changed_files': ['old.py'],
                'test_source': '/app/check.py', 'inputs': {}, 'observed_output': 'PASS', 'assertion': 'retained behavior',
                'tool_use_ids': ['remove-1'], 'command': command, 'result_excerpt': 'PASS'}
            regression = dict(check, scope='regression', capability_id='retained')
            claim = {'checks_passed': True, 'public_content_eligible': True, 'changed_capability_ids': ['old'],
                     'checks': [check], 'regression_checks': [regression]}
            result = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            self.assertTrue(result['verified_checks_passed'])
            self.assertEqual(result['removal_status']['checked_removed_files'], ['old.py'])
            self.assertEqual(result['checks'][0]['capability_execution_status'], 'unknown')
            claim['checks'] = []
            self.assertIsNone(verify_execution(root / 'session', claim, 'functional_validation')['verified_checks_passed'])

    def test_student_trace_requires_the_recorded_blender_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'student'
            write(run / 'library/capabilities.json', {'capabilities': [{'id': 'fixture', 'module': 'sample.py', 'entry_points': ['work']}]})
            (run / 'workspace').mkdir()
            observed = 'CAPABILITY_CALL {"file": "/capabilities/sample.py", "function": "work"}\nPASS\n'
            command = 'blender --python /inspection/trace_capability_calls.py --python /app/check.py'
            events = [{'message': {'content': [{'id': 'student-1', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'student-1', 'content': observed, 'is_error': False}],
                                   'tool_use_result': {'stdout': observed}}}]
            write(run / 'capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            capture = run / 'capture/blender_1'
            write(capture / 'command.json', {'argv': ['--python', '/inspection/trace_capability_calls.py', '--python', '/app/check.py'], 'cwd': '/app'})
            write(capture / 'result.json', {'exit_code': 0})
            (capture / 'code').mkdir()
            (capture / 'code/check.py').write_text('pass')
            (capture / 'stdout.log').write_text(observed)
            (capture / 'stderr.log').write_text('')
            side = {'attempt': {'student_run': str(run)}}
            comparison = {'pairs': [{'pair_id': 'fixture', 'parent': side, 'candidate': side}]}
            result = capability_ledger(None, {}, {}, comparison)['adoption_evidence'][0]
            self.assertEqual(result['runtime_calls'][0]['capability_id'], 'fixture')
            write(capture / 'command.json', {'argv': ['--python', '/app/check.py'], 'cwd': '/app'})
            result = capability_ledger(None, {}, {}, comparison)['adoption_evidence'][0]
            self.assertIsNone(result['runtime_calls'])


if __name__ == '__main__':
    unittest.main()
