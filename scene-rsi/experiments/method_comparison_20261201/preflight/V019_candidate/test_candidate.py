"""Offline candidate checks. No running driver or research role is changed."""
import ast
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest

CANDIDATE = Path(__file__).resolve().parent
ROOT = CANDIDATE.parents[1]
sys.path[:0] = [str(ROOT / 'runtime/harness'), str(ROOT / 'runtime/analysis')]
import run_rsi as rsi
import run_research_agent as research
from run_capability_acquisition import write


class CandidateTests(unittest.TestCase):
    def test_original_instructions_are_preserved(self):
        for name in ['compression.txt', 'direct_teacher.txt']:
            old = (CANDIDATE / 'original_prompts' / name).read_text().splitlines()
            new = iter((CANDIDATE / 'prompts' / name).read_text().splitlines())
            self.assertTrue(all(any(line == item for item in new) for line in old))
            self.assertEqual((ROOT / 'prompts' / name).read_text().splitlines(), old)
        text = (CANDIDATE / 'prompts/compression.txt').read_text()
        for clause in ['ALL distinct corrective directions', 'at most 500 words TOTAL',
                       'at most 200 words', 'Three to six concise directional bullets',
                       'retention_map entries', 'ORIGINAL full guide and ALL supplied corrective reviews']:
            self.assertIn(clause, text)
        self.assertIn('Word-budget omission applies to weak or unverified lessons', text)
        self.assertIn('not to silently dropping a distinct corrective direction', text)
        self.assertIn('set result.json status to insufficient_evidence', text)
        self.assertIn('explicitly record the coverage limitation rather than claim full coverage', text)

    def test_only_stage_ast_changes(self):
        old = ast.parse((CANDIDATE / 'run_comparison.original.py').read_text())
        new = ast.parse((CANDIDATE / 'run_comparison.candidate.py').read_text())
        self.assertEqual(len(old.body), len(new.body))
        changed = [getattr(a, 'name', type(a).__name__) for a, b in zip(old.body, new.body)
                   if ast.dump(a) != ast.dump(b)]
        self.assertEqual(changed, ['stage'])

    def test_prepared_prompt_and_provenance_match_selected_file(self):
        syntax = ast.parse((CANDIDATE / 'run_comparison.candidate.py').read_text())
        function = next(item for item in syntax.body if isinstance(item, ast.FunctionDef) and item.name == 'stage')
        with tempfile.TemporaryDirectory() as directory:
            here = Path(directory)
            shutil.copytree(CANDIDATE / 'prompts', here / 'versions/V019/prompts')
            namespace = {'Path': Path, 'HERE': here, 'SOURCE': ROOT / 'runtime', 'IMPLEMENTATION_VERSION': 'V019-candidate-engineering-test',
                         'research': research, 'rsi': rsi, 'write': write, 'shutil': shutil, 'sys': sys}
            exec(compile(ast.Module(body=[function], type_ignores=[]), str(CANDIDATE), 'exec'), namespace)
            for number, prompt_name in [(None, 'compression'), (1, 'direct_teacher'), (2, 'compression'),
                                        (3, 'compression'), (3, 'direct_teacher'), (3, 'review'), (3, 'gaps')]:
                with self.subTest(round=number, prompt=prompt_name):
                    path = here / (prompt_name + '-' + str(number))
                    shutil.copytree(ROOT / 'prompts', path / 'source_snapshot/method_prompts')
                    config = copy.deepcopy(rsi.read(ROOT / 'terra/input.json'))
                    config['development_gt'] = []
                    launches = []
                    control = SimpleNamespace(directory=path, config=config,
                        record={'current_library': str(ROOT / 'inputs/K0'), 'research_stages': {}, 'execution_sessions': []},
                        save=lambda: None, observe=lambda: None, launch=lambda *args: launches.append(args))
                    manifest = {'engineering_test': True}
                    if number is not None:
                        manifest['round'] = number
                    namespace['stage'](control, 'offline', prompt_name, manifest, [], False)
                    role = path / 'research/offline'
                    expected = ((here / 'versions/V019/prompts') if number is not None and number >= 3
                                 and prompt_name in ['compression', 'direct_teacher'] else path / 'source_snapshot/method_prompts') / (prompt_name + '.txt')
                    invocation = rsi.read(role / 'inputs/invocation.json')
                    self.assertEqual(invocation['prompt_source'], str(expected))
                    self.assertEqual(rsi.read(role / 'input.json')['prompt_source'], str(expected))
                    self.assertEqual(control.record['research_stages']['offline']['prompt_source'], str(expected))
                    actual = (role / 'session/inputs/prompt.txt').read_text()
                    self.assertTrue(actual.startswith(expected.read_text()))
                    self.assertEqual(invocation['prompt'], actual)
                    self.assertEqual(len(launches), 1)  # Stub recorded intent; nothing was executed.


if __name__ == '__main__':
    unittest.main()
