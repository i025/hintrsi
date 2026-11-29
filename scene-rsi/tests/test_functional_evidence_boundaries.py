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


def blender_capture(root, number, source, output):
    capture = root / 'session/capture' / ('blender_' + str(number))
    write(capture / 'command.json', {'argv': ['--python', source], 'cwd': '/app'})
    write(capture / 'result.json', {'exit_code': 0})
    path = capture / 'code' / source.removeprefix('/app/')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('print(' + repr(output) + ')')
    (capture / 'stdout.log').write_text(output)
    (capture / 'stderr.log').write_text('')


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
            observed_regression = observed.replace('\nPASS\n', '\nREGPASS\n')
            command = 'blender --python /inspection/trace_capability_calls.py --python /app/check.py'
            events = [{'message': {'content': [{'id': 'call-1', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'call-1', 'content': observed, 'is_error': False}],
                                   'tool_use_result': {'stdout': observed}}},
                      {'message': {'content': [{'id': 'call-2', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'call-2', 'content': observed_regression, 'is_error': False}],
                                   'tool_use_result': {'stdout': observed_regression}}}]
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            capture = root / 'session/capture/blender_1'
            write(capture / 'command.json', {'argv': ['--python', '/inspection/trace_capability_calls.py',
                                                       '--python', '/app/check.py'], 'cwd': '/app'})
            write(capture / 'result.json', {'exit_code': 0})
            (capture / 'code').mkdir()
            (capture / 'code/check.py').write_text('assert work() == 1\n')
            (capture / 'stdout.log').write_text(observed)
            (capture / 'stderr.log').write_text('')
            shutil.copytree(capture, root / 'session/capture/blender_2')
            (root / 'session/capture/blender_2/stdout.log').write_text(observed_regression)
            claim = {'checks_passed': True, 'public_content_eligible': True, 'changed_capability_ids': ['sample'],
                'checks': [{'kind': 'functional', 'scope': 'new_or_modified', 'representation': 'executable',
                    'status': 'passed', 'capability_id': 'sample', 'changed_files': ['sample.py'],
                    'target_entry': {'module': 'sample.py', 'function': 'work'}, 'test_source': '/app/check.py',
                    'inputs': {'example': 1}, 'observed_output': 'PASS', 'assertion': 'output is one',
                    'tool_use_ids': ['call-1'], 'command': command, 'result_excerpt': 'PASS', 'result_marker': 'PASS'}]}
            regression = copy.deepcopy(claim['checks'][0])
            regression['scope'] = 'regression'
            regression['capability_id'] = 'sample'
            regression['retained_behavior'] = 'the parent work entry remains callable'
            regression['inputs'] = {'example': 0}
            regression['assertion'] = 'retained call returns the recorded result'
            regression['tool_use_ids'] = ['call-2']
            regression['result_excerpt'] = 'REGPASS'
            regression['result_marker'] = 'REGPASS'
            regression['observed_output'] = 'REGPASS'
            claim['regression_checks'] = [regression]
            result = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            self.assertTrue(result['recorded_checks_passed'])
            self.assertIsNone(result['verified_checks_passed'])
            self.assertEqual(result['checks'][0]['capability_execution_status'], 'recorded_entry')
            # Text checks may name an instruction in natural language even
            # when the same Blender invocation emits Python trace events.
            described = copy.deepcopy(claim)
            described['checks'][0].update(representation='text', target_entry='SKILL.md: Support diagnostics')
            described['regression_checks'][0]['target_entry'] = 'a textual description, not a Python entry'
            described_result = verify_execution(root / 'session', described, 'functional_validation')
            self.assertEqual(described_result['checks'][0]['target_entry'], 'SKILL.md: Support diagnostics')
            self.assertEqual(described_result['checks'][0]['capability_execution_status'], 'unknown')
            self.assertEqual(described_result['regression_checks'][0]['parent_behavior_linkage'], 'unknown')
            self.assertIsNone(described_result['verified_checks_passed'])
            described['checks'][0]['representation'] = 'executable'
            self.assertIsNone(verify_execution(root / 'session', described, 'functional_validation')['verified_checks_passed'])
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
            wrong['regression_checks'][0]['retained_behavior'] = ''
            self.assertIsNone(verify_execution(root / 'session', wrong, 'functional_validation')['verified_checks_passed'])
            no_id = copy.deepcopy(claim)
            no_id['regression_checks'][0].pop('capability_id')
            self.assertTrue(verify_execution(root / 'session', no_id, 'functional_validation')['recorded_checks_passed'])
            duplicate = copy.deepcopy(claim)
            duplicate['regression_checks'][0].update(inputs=claim['checks'][0]['inputs'], assertion=claim['checks'][0]['assertion'])
            self.assertIsNone(verify_execution(root / 'session', duplicate, 'functional_validation')['verified_checks_passed'])
            same_execution = copy.deepcopy(claim)
            same_execution['regression_checks'][0].update(tool_use_ids=['call-1'], result_excerpt='PASS', observed_output='PASS')
            same_result = verify_execution(root / 'session', same_execution, 'functional_validation')
            self.assertIsNone(same_result['verified_checks_passed'])
            self.assertFalse(same_result['regression_checks'][0]['separate_execution_from_change_checks'])
            (parent / 'sample.py').write_text('def unrelated(): return 0\n')
            new_only = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            self.assertIsNone(new_only['verified_checks_passed'])
            self.assertEqual(new_only['regression_checks'][0]['parent_behavior_linkage'], 'unknown')
            (parent / 'sample.py').write_text('def work(): return 0\n')
            write(root / 'inputs/research.json', {'parent_library': str(root / 'missing'), 'representation': 'executable'})
            self.assertIsNone(verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')['verified_checks_passed'])
            write(root / 'inputs/research.json', {'parent_library': str(parent), 'representation': 'executable'})
            self.assertNotIn('transfer', result['checks'][0]['capability_execution_status'])

            # A mere label is not proof that an earlier failure was superseded.
            corrected = copy.deepcopy(claim)
            corrected['regression_checks'].append({'status': 'failed', 'failure_origin': 'test_script', 'superseded_by': 'test-v2'})
            self.assertIsNone(verify_execution(root / 'session', corrected, 'functional_validation')['verified_checks_passed'])
            corrected['regression_checks'][-1]['failure_origin'] = 'candidate'
            corrected['regression_checks'][-1].pop('superseded_by')
            self.assertIsNone(verify_execution(root / 'session', corrected, 'functional_validation')['verified_checks_passed'])
            shutil.rmtree(capture)
            shutil.rmtree(root / 'session/capture/blender_2')
            result = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            self.assertIsNone(result['verified_checks_passed'])
            self.assertEqual(result['checks'][0]['capability_execution_status'], 'unknown')

    def test_raw_sdk_evidence_and_recorded_test_revision(self):
        # All events and scripts here are synthetic engineering fixtures.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in [root / 'seed/library', root / 'session/workspace/library']:
                folder.mkdir(parents=True)
                (folder / 'SKILL.md').write_text('changed')
            workspace = root / 'session/workspace'
            (workspace / 'failed.py').write_text('assert False')
            (workspace / 'revised.py').write_text('assert True')
            write(root / 'inputs/research.json', {'parent_library': None, 'representation': 'executable'})
            old_command = 'blender --python /app/failed.py'
            new_command = 'echo preparing; blender --python /app/revised.py'
            old_output = 'Traceback (most recent call last):\nAssertionError\n'
            new_output = 'PASS real raw output\n'
            events = [
                {'message': {'content': [{'id': 'old', 'name': 'Bash', 'input': {'command': old_command}}]}},
                {'message': {'content': [{'tool_use_id': 'old', 'content': old_output, 'is_error': True}], 'tool_use_result': {'stdout': old_output}}},
                {'message': {'content': [{'id': 'new', 'name': 'Bash', 'input': {'command': new_command}}]}},
                {'message': {'content': [{'tool_use_id': 'new', 'content': new_output, 'is_error': False}], 'tool_use_result': {'stdout': new_output}}}]
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            for n, name, text, code, exit_code in [(1, 'failed.py', old_output, 'assert False', 1),
                                                     (2, 'revised.py', new_output, 'assert True', 0)]:
                capture = root / 'session/capture' / f'blender_{n}'
                write(capture / 'command.json', {'argv': ['--python', '/app/' + name], 'cwd': '/app'})
                write(capture / 'result.json', {'exit_code': exit_code})
                (capture / 'code').mkdir()
                (capture / 'code' / name).write_text(code)
                (capture / 'stdout.log').write_text(text)
                (capture / 'stderr.log').write_text('')
            revised = {'id': 'revised', 'kind': 'functional', 'scope': 'new_or_modified',
                'representation': 'text', 'status': 'passed', 'capability_id': 'example',
                'changed_files': ['SKILL.md'], 'test_source': '/app/revised.py', 'inputs': {},
                'observed_output': 'A description, not a verbatim log excerpt', 'assertion': 'example',
                'tool_use_ids': ['new'], 'command': 'blender --python /app/revised.py', 'result_excerpt': 'not verbatim',
                'result_marker': 'PASS real raw output'}
            failed = dict(revised, id='failed', status='failed', test_source='/app/failed.py', tool_use_ids=['old'],
                          failure_origin='test_script', superseded_by='revised',
                          failure_diagnosis={'explanation': 'The test assertion was malformed.',
                              'test_revision': 'Corrected the assertion.', 'evidence_tool_use_ids': ['old']})
            claim = {'checks_passed': True, 'public_content_eligible': True, 'changed_capability_ids': ['example'],
                     'checks': [failed, revised], 'regression_checks': []}
            result = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            # Even a dishonest "test error" diagnosis plus a modified script
            # cannot erase a genuine capability failure without semantic review.
            self.assertIsNone(result['verified_checks_passed'])
            self.assertTrue(result['recorded_checks_passed'])
            self.assertTrue(result['supersession_review_required'])
            self.assertEqual(result['checks'][1]['actual_tool_calls'][0]['command'], new_command)
            self.assertEqual(result['checks'][1]['actual_tool_calls'][0]['result'], new_output)
            self.assertEqual(result['checks'][0]['supersession_status'], 'linked_script_revision_diagnosis_requires_semantic_review')
            for change in [dict(failure_origin='candidate'), dict(failure_origin='unknown')]:
                changed = copy.deepcopy(claim)
                changed['checks'][0].update(change)
                self.assertIsNone(verify_execution(root / 'session', changed, 'functional_validation')['verified_checks_passed'])
            for origin in ['candidate', 'test_script', 'unknown']:
                changed = copy.deepcopy(claim)
                changed['checks_passed'] = False
                changed['checks'][0]['failure_origin'] = origin
                changed['checks'][0].pop('superseded_by')
                outcome = verify_execution(root / 'session', changed, 'functional_validation')
                self.assertFalse(outcome['recorded_checks_passed'])
                self.assertIsNone(outcome['verified_checks_passed'])
                self.assertTrue(outcome['checks'][0]['execution_linked'])
            changed = copy.deepcopy(claim)
            changed['checks_passed'] = False
            changed['checks'][0].update(tool_use_ids=['nonexistent'], failure_origin='candidate')
            changed['checks'][0].pop('superseded_by')
            outcome = verify_execution(root / 'session', changed, 'functional_validation')
            self.assertIsNone(outcome['recorded_checks_passed'])
            self.assertIsNone(outcome['verified_checks_passed'])
            self.assertFalse(outcome['checks_passed'])
            for key in ['failure_diagnosis', 'superseded_by']:
                changed = copy.deepcopy(claim)
                changed['checks'][0].pop(key)
                self.assertIsNone(verify_execution(root / 'session', changed, 'functional_validation')['verified_checks_passed'])
            changed = copy.deepcopy(claim)
            changed['checks'][0]['failure_diagnosis']['evidence_tool_use_ids'] = ['missing']
            self.assertIsNone(verify_execution(root / 'session', changed, 'functional_validation')['verified_checks_passed'])
            (root / 'session/capture/blender_2/code/revised.py').write_text('assert False')
            self.assertIsNone(verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')['verified_checks_passed'])

    def test_echoed_script_and_falsely_reported_pass_never_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in [root / 'seed/library', root / 'session/workspace/library']:
                folder.mkdir(parents=True)
                (folder / 'SKILL.md').write_text('new guidance')
            (root / 'session/workspace/test.py').write_text('raise RuntimeError("never executed")')
            write(root / 'inputs/research.json', {'parent_library': None, 'representation': 'executable'})
            command = 'echo /app/test.py'
            events = [{'message': {'content': [{'id': 'e', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'e', 'content': 'complete failure of all checks', 'is_error': False}],
                                   'tool_use_result': {'stdout': 'complete failure of all checks'}}}]
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            check = {'id': 't', 'kind': 'functional', 'scope': 'new_or_modified', 'representation': 'text',
                     'status': 'passed', 'capability_id': 'x', 'changed_files': ['SKILL.md'],
                     'test_source': '/app/test.py', 'inputs': {}, 'observed_output': 'all tests passed',
                     'assertion': 'all tests passed', 'tool_use_ids': ['e'], 'result_marker': 'failure'}
            claim = {'checks_passed': True, 'public_content_eligible': True, 'changed_capability_ids': ['x'],
                     'checks': [check], 'regression_checks': []}
            result = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            self.assertFalse(result['checks'][0]['test_source_recorded'])
            self.assertIsNone(result['recorded_checks_passed'])
            self.assertIsNone(result['verified_checks_passed'])
            # Even a real execution and a matching marker cannot establish
            # that the model's contradictory interpretation is correct.
            command = 'blender --python /app/test.py'
            actual = 'FAIL actual result'
            events[0]['message']['content'][0]['input']['command'] = command
            events[1]['message']['content'][0]['content'] = actual
            events[1]['message']['tool_use_result']['stdout'] = actual
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            blender_capture(root, 1, '/app/test.py', actual)
            claim['checks'][0]['result_marker'] = 'FAIL'
            result = verify_execution(root / 'session', claim, 'functional_validation')
            self.assertTrue(result['checks'][0]['test_source_recorded'])
            self.assertTrue(result['recorded_checks_passed'])
            self.assertIsNone(result['verified_checks_passed'])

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
            command = 'blender --python /app/check.py'
            events = [{'message': {'content': [{'id': 'text-1', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'text-1', 'content': 'PASS', 'is_error': False}], 'tool_use_result': {'stdout': 'PASS'}}}]
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            blender_capture(root, 1, '/app/check.py', 'PASS')
            claim = {'checks_passed': True, 'public_content_eligible': True, 'changed_capability_ids': ['workflow'],
                'checks': [{'kind': 'functional', 'scope': 'new_or_modified', 'representation': 'workflow',
                    'status': 'passed', 'capability_id': 'workflow', 'changed_files': ['SKILL.md'],
                    'test_source': '/app/check.py', 'inputs': {}, 'observed_output': 'PASS', 'assertion': 'observed',
                    'tool_use_ids': ['text-1'], 'command': command, 'result_excerpt': 'PASS', 'result_marker': 'PASS'}]}
            result = verify_execution(root / 'session', claim, 'functional_validation')
            self.assertTrue(result['recorded_checks_passed'])
            self.assertIsNone(result['verified_checks_passed'])
            self.assertEqual(result['checks'][0]['capability_execution_status'], 'unknown')
            self.assertEqual(result['regression_status'], 'not_applicable_no_parent')
            write(root / 'inputs/research.json', {'parent_library': str(parent), 'representation': 'executable'})
            result = verify_execution(root / 'session', claim, 'functional_validation')
            self.assertIsNone(result['verified_checks_passed'])
            self.assertEqual(result['regression_status'], 'unknown_or_failed')

    def test_idless_a3_entry_can_be_linked_without_counting_a_new_entry_as_regression(self):
        # Synthetic execution events exercise association only; no A3 behavior is evaluated here.
        library = ROOT / 'experiments/student_execution/stage_04_code_review/preflight/a3/library'
        if not library.exists():
            self.skipTest('Historical A3 library is not included in this checkout')
        manifest = json.loads((library / 'capabilities.json').read_text())
        self.assertTrue(any(row['module'] == 'spatial.py' and 'project_points' in row['entry_points']
                            for row in manifest['capabilities']))
        self.assertTrue(all('id' not in row for row in manifest['capabilities']))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = root / 'parent'
            shutil.copytree(library, parent)
            for folder in [root / 'seed/library', root / 'session/workspace/library']:
                shutil.copytree(library, folder)
                with (folder / 'spatial.py').open('a') as output:
                    output.write('\n\ndef added_for_fixture():\n    return 1\n')
            (root / 'session/workspace/check.py').write_text('fixture assertions')
            write(root / 'inputs/research.json', {'parent_library': str(parent)})
            probe = ROOT / 'analysis/trace_capability_calls.py'
            source = 'def project_points(): pass\ndef added_for_fixture(): pass\nproject_points()\nadded_for_fixture()\n'
            script = 'import runpy\nrunpy.run_path(%r)\nexec(compile(%r, %r, "exec"))\nprint("PASS")' % (str(probe), source, '/app/library/spatial.py')
            observed = subprocess.check_output([sys.executable, '-c', script], text=True)
            observed_regression = observed.replace('\nPASS\n', '\nREGPASS\n')
            command = 'blender --python /inspection/trace_capability_calls.py --python /app/check.py'
            events = [{'message': {'content': [{'id': 'a3-1', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'a3-1', 'content': observed, 'is_error': False}],
                                   'tool_use_result': {'stdout': observed}}},
                      {'message': {'content': [{'id': 'a3-2', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'a3-2', 'content': observed_regression, 'is_error': False}],
                                   'tool_use_result': {'stdout': observed_regression}}}]
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            capture = root / 'session/capture/blender_1'
            write(capture / 'command.json', {'argv': ['--python', '/inspection/trace_capability_calls.py', '--python', '/app/check.py'], 'cwd': '/app'})
            write(capture / 'result.json', {'exit_code': 0})
            (capture / 'code').mkdir()
            (capture / 'code/check.py').write_text('fixture assertions')
            (capture / 'stdout.log').write_text(observed)
            (capture / 'stderr.log').write_text('')
            shutil.copytree(capture, root / 'session/capture/blender_2')
            (root / 'session/capture/blender_2/stdout.log').write_text(observed_regression)
            check = {'kind': 'functional', 'scope': 'new_or_modified', 'representation': 'executable', 'status': 'passed',
                     'capability_id': 'spatial', 'changed_files': ['spatial.py'],
                     'target_entry': {'module': 'spatial.py', 'function': 'added_for_fixture'},
                     'test_source': '/app/check.py', 'inputs': {'fixture': 'new'}, 'observed_output': 'PASS',
                     'assertion': 'new result', 'tool_use_ids': ['a3-1'], 'command': command, 'result_excerpt': 'PASS', 'result_marker': 'PASS'}
            regression = dict(check, scope='regression', target_entry={'module': 'spatial.py', 'function': 'project_points'},
                              inputs={'fixture': 'old'}, assertion='old result', retained_behavior='existing entry',
                              tool_use_ids=['a3-2'], result_excerpt='REGPASS', observed_output='REGPASS', result_marker='REGPASS')
            claim = {'checks_passed': True, 'public_content_eligible': True, 'changed_capability_ids': ['spatial'],
                     'checks': [check], 'regression_checks': [regression]}
            result = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            self.assertTrue(result['recorded_checks_passed'])
            self.assertIsNone(result['verified_checks_passed'])
            self.assertEqual(result['regression_checks'][0]['parent_behavior_linkage'], 'same_entry_unchanged')
            same_description = copy.deepcopy(claim)
            same_description['regression_checks'][0].update(inputs=check['inputs'], assertion=check['assertion'])
            self.assertTrue(verify_execution(root / 'session', same_description, 'functional_validation')['recorded_checks_passed'])
            claim['regression_checks'][0]['target_entry']['function'] = 'added_for_fixture'
            self.assertIsNone(verify_execution(root / 'session', claim, 'functional_validation')['verified_checks_passed'])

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
            command = 'blender --python /app/check.py'
            events = [{'message': {'content': [{'id': 'remove-1', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'remove-1', 'content': 'REMOVAL_OK', 'is_error': False}], 'tool_use_result': {'stdout': 'REMOVAL_OK'}}},
                      {'message': {'content': [{'id': 'remove-2', 'name': 'Bash', 'input': {'command': command}}]}},
                      {'message': {'content': [{'tool_use_id': 'remove-2', 'content': 'REGRESSION_OK', 'is_error': False}], 'tool_use_result': {'stdout': 'REGRESSION_OK'}}}]
            write(root / 'session/capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(row) for row in events)}})
            blender_capture(root, 1, '/app/check.py', 'REMOVAL_OK')
            blender_capture(root, 2, '/app/check.py', 'REGRESSION_OK')
            check = {'kind': 'functional', 'scope': 'removal', 'representation': 'workflow',
                'status': 'passed', 'capability_id': 'old', 'changed_files': ['old.py'],
                'test_source': '/app/check.py', 'inputs': {}, 'observed_output': 'REMOVAL_OK', 'assertion': 'retained behavior',
                'tool_use_ids': ['remove-1'], 'command': command, 'result_excerpt': 'REMOVAL_OK', 'result_marker': 'REMOVAL_OK'}
            regression = dict(check, scope='regression', capability_id='retained')
            regression.update(retained_behavior='retained instructions', assertion='instructions remain available',
                              tool_use_ids=['remove-2'], result_excerpt='REGRESSION_OK', observed_output='REGRESSION_OK', result_marker='REGRESSION_OK',
                              parent_behavior_evidence={'file': 'SKILL.md', 'parent_excerpt': 'retained', 'candidate_excerpt': 'retained'})
            claim = {'checks_passed': True, 'public_content_eligible': True, 'changed_capability_ids': ['old'],
                     'checks': [check], 'regression_checks': [regression]}
            result = verify_execution(root / 'session', copy.deepcopy(claim), 'functional_validation')
            self.assertTrue(result['recorded_checks_passed'])
            self.assertIsNone(result['verified_checks_passed'])
            self.assertEqual(result['removal_status']['checked_removed_files'], ['old.py'])
            self.assertEqual(result['checks'][0]['capability_execution_status'], 'unknown')
            no_text = copy.deepcopy(claim)
            no_text['regression_checks'][0].pop('parent_behavior_evidence')
            self.assertIsNone(verify_execution(root / 'session', no_text, 'functional_validation')['verified_checks_passed'])
            deleted = copy.deepcopy(claim)
            deleted['regression_checks'][0]['parent_behavior_evidence']['file'] = 'old.py'
            self.assertIsNone(verify_execution(root / 'session', deleted, 'functional_validation')['verified_checks_passed'])
            fabricated = copy.deepcopy(claim)
            fabricated['regression_checks'][0]['parent_behavior_evidence']['candidate_excerpt'] = 'not in candidate'
            self.assertIsNone(verify_execution(root / 'session', fabricated, 'functional_validation')['verified_checks_passed'])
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
