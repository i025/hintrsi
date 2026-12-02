"""Compression resolves stable teacher paths using real retained preflight evidence."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'runtime/harness'), str(ROOT / 'runtime/analysis')]
import run_research_agent as research

spec = importlib.util.spec_from_file_location('teacher_history_driver', ROOT / 'run_comparison.py')
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


class TeacherHistory(unittest.TestCase):
    def test_current_compressor_can_resolve_old_stage_and_generated_images(self):
        retained = ROOT / 'preflight/teacher_continuity/probe_A1'
        with tempfile.TemporaryDirectory() as temporary:
            study = Path(temporary) / 'study'
            review = study / 'research/review-B00'
            review.mkdir(parents=True)
            for relative in ['inputs', 'session/workspace']:
                shutil.copytree(retained / relative, review / relative)
            for name in ['input.json', 'human_teacher_evidence.json']:
                shutil.copy2(retained / name, review / name)
            # Engineering fixture only: this does not turn the neutral probe into
            # a research diagnosis or fabricate a new model output.
            diagnosis = review / 'session/workspace/diagnosis.json'
            diagnosis.write_text('{"engineering_fixture":true}')
            rows, sources, copies = driver.history(types.SimpleNamespace(directory=study), 'H', 1)
            row = rows[0]
            self.assertTrue(all(alias['original_guest'].startswith('/teacher/probe_A1/research/')
                                for alias in row['research_input_aliases']))
            aliases = row['generated_evidence_aliases']
            image = next(alias for alias in aliases if alias['original_guest'].endswith('.png')
                         and 'E0001' in alias['original_guest'])
            target = Path(temporary) / 'compression'
            research.prepare(target, {'role': 'summary', 'model': 'gpt-6-astra', 'reasoning_effort': 'medium',
                'inputs': {'engineering_fixture': True, 'review_evidence_mapping': rows},
                'evidence': sources, 'development_gt': [], 'gt_authorized': False,
                'budget': {'seconds': 1500, 'calls': 18, 'cpus': [2, 3, 4, 5], 'port': 23901}})
            for source, destination in copies:
                path = target / 'inputs' / destination
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, path)
            index = json.loads((target / 'inputs/evidence_index.json').read_text())
            linked = next(entry for entry in index['files'] if entry['source'] == image['source'])
            self.assertEqual((target / linked['path'].lstrip('/')).read_bytes(), Path(image['source']).read_bytes())
            session = json.loads((target / 'session/inputs/session.json').read_text())
            self.assertFalse(any('development_gt' in mount['target'] for mount in session['readonly_mounts']))
            self.assertTrue((target / 'inputs' / row['teacher_evidence_record'].removeprefix('/research/')).is_file())
            for alias in row['research_input_aliases']:
                self.assertEqual((target / 'inputs' / alias['current_guest'].removeprefix('/research/')).read_bytes(),
                                 Path(alias['source']).read_bytes())


if __name__ == '__main__':
    unittest.main()
