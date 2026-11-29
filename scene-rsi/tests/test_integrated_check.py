"""Offline reference feedback contracts using preserved integrated research artifacts."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / 'experiments/autonomous_research_20261128/integrated/session_03'
sys.path.insert(0, str(ROOT / 'harness'))
import run_research_agent as research


def read(path):
    return json.loads(path.read_text())


class IntegratedCheck(unittest.TestCase):
    def test_prepare_retains_scope_and_rejects_raw_gt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = {'role': 'integrated', 'inputs': {'trajectories': []},
                      'budget': {'seconds': 600, 'calls': 40, 'cpus': [1], 'port': 20001},
                      'evidence': [], 'gt_authorized': False}
            directory = research.prepare(root / 'role', config)
            invocation = read(directory / 'inputs/invocation.json')
            self.assertEqual(invocation['session']['task_kind'], 'research_integrated')
            self.assertEqual(invocation['seconds'], 600)
            self.assertIn('/inspection/integrated_check.py', invocation['prompt'])
            self.assertTrue((directory / 'inspection/integrated_check.py').is_file())
            self.assertNotIn('/development_gt', [x['target'] for x in invocation['session']['readonly_mounts']])
            config.update(gt_authorized=True, development_gt=['/not/mounted'])
            with self.assertRaises(ValueError):
                research.prepare(root / 'raw-gt', config)

    def test_historical_records_can_be_checked_revised_and_checked_again(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            workspace = root / 'workspace'
            workspace.mkdir()
            shutil.copytree(HISTORY / 'session/workspace/research', workspace / 'research')
            inputs = HISTORY / 'inputs'
            ctcd = read(workspace / 'research/ctcd.json')
            self.assertTrue(ctcd['hypotheses'])
            original = ctcd['hypotheses'][0]['alignment_group_ids']
            ctcd['hypotheses'][0]['alignment_group_ids'] = ['unknown-engineering-test-group']
            (workspace / 'research/ctcd.json').write_text(json.dumps(ctcd))
            command = [sys.executable, str(ROOT / 'harness/integrated_check.py'),
                       '--workspace', str(workspace), '--inputs', str(inputs)]
            first = Path(subprocess.check_output(command, text=True).strip())
            first_checked = read(first / 'ctcd_checked.json')
            linkage = first_checked['hypotheses'][0]['contrast_evidence_linkage']
            self.assertEqual(linkage['status'], 'unresolved_hypothesis')
            self.assertTrue(any('unknown-engineering-test-group' in issue for issue in linkage['uncertainties']))
            ctcd['hypotheses'][0]['alignment_group_ids'] = original
            (workspace / 'research/ctcd.json').write_text(json.dumps(ctcd))
            second = Path(subprocess.check_output(command, text=True).strip())
            self.assertNotEqual(first, second)
            self.assertEqual(read(first / 'ctcd_input.json')['hypotheses'][0]['alignment_group_ids'], ['unknown-engineering-test-group'])
            self.assertEqual(read(second / 'ctcd_input.json')['hypotheses'][0]['alignment_group_ids'], original)
            self.assertTrue(read(second / 'status.json')['states_available'])
            self.assertTrue((second / 'expanded_comparisons.json').exists())


if __name__ == '__main__':
    unittest.main()
