"""Offline check of the real stage -> prepare -> run -> execute signature boundary."""
import ast
import copy
import inspect
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'runtime/harness'), str(ROOT / 'runtime/analysis')]
import run_rsi as rsi
import run_research_agent as research
import run_sdk_session
from run_capability_acquisition import write

CASES = [(None, 'compression'), (1, 'direct_teacher'), (2, 'compression'),
         (3, 'compression'), (3, 'direct_teacher'), (2, 'review'), (3, 'gaps'), (3, 'review')]
CHECKED = []
SIGNATURE = inspect.signature(run_sdk_session.execute)


class InvocationBoundaryTests(unittest.TestCase):
    def test_archived_v019_failure_is_reproduced_without_execution(self):
        for arm, name in [('sol', 'compress-H03'), ('astra', 'review-H02')]:
            directory = ROOT / arm / 'study/research' / (name + '-V019-startup-failure')
            invocation = rsi.read(directory / 'inputs/invocation.json')
            self.assertEqual(set(invocation) - set(SIGNATURE.parameters), {'prompt_source'})
            with self.assertRaisesRegex(TypeError, 'prompt_source'):
                SIGNATURE.bind(**invocation)
            self.assertEqual(rsi.read(directory / 'execution_error.json')['type'], 'TypeError')
            self.assertFalse((directory / 'session/bridge/model_requests.jsonl').exists())

    def test_actual_active_stage_reaches_run_with_exact_executor_signature(self):
        syntax = ast.parse((ROOT / 'run_comparison.py').read_text())
        function = next(n for n in syntax.body if isinstance(n, ast.FunctionDef) and n.name == 'stage')
        version = next(n.value.value for n in syntax.body if isinstance(n, ast.Assign)
                       and any(isinstance(t, ast.Name) and t.id == 'IMPLEMENTATION_VERSION' for t in n.targets))
        with tempfile.TemporaryDirectory(prefix='scene-rsi-v021-boundary-') as temporary:
            here = Path(temporary)
            shutil.copytree(ROOT / 'versions/V019/prompts', here / 'versions/V019/prompts')
            namespace = {'Path': Path, 'HERE': here, 'SOURCE': ROOT / 'runtime',
                         'IMPLEMENTATION_VERSION': version, 'research': research, 'rsi': rsi,
                         'write': write, 'shutil': shutil, 'sys': sys}
            exec(compile(ast.Module(body=[function], type_ignores=[]), str(ROOT / 'run_comparison.py'), 'exec'), namespace)
            for number, prompt_name in CASES:
                with self.subTest(round=number, prompt=prompt_name):
                    directory = here / (prompt_name + '-' + str(number))
                    shutil.copytree(ROOT / 'prompts', directory / 'source_snapshot/method_prompts')
                    configuration = copy.deepcopy(rsi.read(ROOT / 'terra/input.json'))
                    configuration['development_gt'] = []
                    manifest = {'engineering_test': True}
                    if number is not None:
                        manifest['round'] = number
                    launches = []
                    def launch(name, argv, calls, seconds):
                        launches.append((name, argv, calls, seconds))
                        # Exercise the real run boundary, but never call its actual executor.
                        research.run(Path(argv[-1]))
                    control = SimpleNamespace(directory=directory, config=configuration,
                        record={'current_library': str(ROOT / 'inputs/K0'), 'research_stages': {}, 'execution_sessions': []},
                        save=lambda: None, observe=lambda: None, launch=launch)
                    with patch.object(research, 'execute', autospec=True,
                                      side_effect=lambda **arguments: SIGNATURE.bind(**arguments)) as executor:
                        namespace['stage'](control, 'offline', prompt_name, manifest, [], False)
                        executor.assert_called_once()
                    role = directory / 'research/offline'
                    invocation = rsi.read(role / 'inputs/invocation.json')
                    bound = SIGNATURE.bind(**invocation)
                    self.assertEqual(set(invocation), set(SIGNATURE.parameters))
                    self.assertNotIn('prompt_source', invocation)
                    expected = ((here / 'versions/V019/prompts') if number is not None and number >= 3
                                and prompt_name in ['compression', 'direct_teacher']
                                else directory / 'source_snapshot/method_prompts') / (prompt_name + '.txt')
                    self.assertEqual(rsi.read(role / 'input.json')['prompt_source'], str(expected))
                    self.assertEqual(control.record['research_stages']['offline']['prompt_source'], str(expected))
                    self.assertTrue(invocation['prompt'].startswith(expected.read_text()))
                    self.assertEqual(invocation['prompt'], (role / 'session/inputs/prompt.txt').read_text())
                    self.assertEqual(invocation['session']['initial_images'], [])
                    self.assertEqual(rsi.read(role / 'research.json')['status'], 'collected')
                    self.assertFalse((role / 'execution_error.json').exists())
                    self.assertFalse((role / 'session/bridge/model_requests.jsonl').exists())
                    self.assertEqual(len(launches), 1)
                    CHECKED.append({'round': number, 'prompt': prompt_name, 'implementation_version': version,
                        'signature_bound': True, 'real_research_run_exercised': True,
                        'executor': 'autospec mock; no process, model, authentication or network access',
                        'invocation_keys': list(bound.arguments), 'provenance_in_input_and_stage': True,
                        'actual_prompt_matches_selected_file': True, 'model_requests': 0})


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(InvocationBoundaryTests))
    from datetime import datetime, timezone
    write(Path(__file__).parent / 'independent_signature_verification.json', {
        'kind': 'real_prepare_run_executor_signature_regression',
        'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'status': 'passed' if result.wasSuccessful() else 'failed',
        'tests_run': result.testsRun, 'cases': CHECKED, 'execute_signature': str(SIGNATURE),
        'archived_v019_failures_reproduced_by_binding_only': 2,
        'models_called': 0, 'Blender_executions': 0, 'active_source_modified': False,
        'production_runs_modified': False, 'scope': 'Temporary prepared research directories; active stage AST and real prepare/run; actual execute replaced by exact-signature autospec.',
        'limitation': 'Verifies entry-boundary compatibility, not actual model behavior or research quality.'})
    sys.exit(0 if result.wasSuccessful() else 1)
