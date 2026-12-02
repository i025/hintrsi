"""Offline engineering check using the actual interrupted Gap budget record."""
import copy
import json
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import resume_gap


class GapContinuationTest(unittest.TestCase):
    def test_missing_gap_remains_execution_record_not_findings(self):
        directory = ROOT / 'astra/study'
        control = SimpleNamespace(directory=directory,
            config={'budgets': {'student': {}}},
            record={'research_stages': {'gaps-N02': {'continued_attempt': str(directory / 'research/gaps-N02-continued-01')}}})
        with patch.object(resume_gap.study, 'source_bundle', return_value=({}, [], [], [])), \
             patch.object(resume_gap.study, 'history', return_value=([], [], [])), \
             patch.object(resume_gap.study, 'stage') as stage:
            resume_gap.study.direct(control, 2, teacher=True)
        inputs = stage.call_args.args[3]
        copies = stage.call_args.args[6]
        self.assertEqual(inputs['gap_output_status'], 'missing_after_recorded_attempts')
        source = next(source for source, target in copies if target == 'gaps.json')
        self.assertEqual(source.name, 'research.json')
        self.assertIsNone(json.loads(source.read_text())['output'])

    def test_actual_remaining_budget_and_preserved_attempt(self):
        source = ROOT / 'astra/study/research/gaps-N02'
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            old = directory / 'research/gaps-N02'
            for relative in ['input.json', 'session/status.json', 'session/bridge/model_requests.jsonl']:
                target = old / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source / relative, target)
            before = {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()}
            control = SimpleNamespace(directory=directory,
                config={'budgets': {'roles': {'gaps': copy.deepcopy(json.loads((old / 'input.json').read_text())['budget'])}}},
                record={'research_stages': {'gaps-N02': {'status': 'failed_or_stopped'}}},
                observe=lambda: None, save=lambda: None)
            def direct(actual, number, stage_name):
                self.assertEqual(actual.config['budgets']['roles']['gaps']['calls'], 2)
                self.assertEqual(actual.config['budgets']['roles']['gaps']['seconds'], 508)
                output = directory / 'research' / stage_name / 'session/workspace'
                output.mkdir(parents=True)
                (output / 'result.json').write_text('{"engineering_fixture":true}')
                return output
            with patch.object(resume_gap.study, 'controller', return_value=control), patch.object(resume_gap.study, 'direct', side_effect=direct):
                resume_gap.resume('astra', 2)
            after = {str(p.relative_to(old)): p.read_bytes() for p in old.rglob('*') if p.is_file()}
            self.assertEqual(before, after)
            self.assertTrue(Path(control.record['research_stages']['gaps-N02']['continued_output']).is_file())
            self.assertEqual(control.record['research_stages']['gaps-N02']['status'], 'failed_or_stopped')


if __name__ == '__main__':
    unittest.main()
