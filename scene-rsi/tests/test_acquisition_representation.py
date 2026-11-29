"""Offline contracts for independent acquisition and optional text representation."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))
import run_research_agent as research
from run_capability_acquisition import write

HISTORICAL = ROOT / 'experiments/autonomous_research_resume_20261129/a3_rsi/rounds/R002/candidates/C01/acquisition/candidate/library'


class AcquisitionRepresentation(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='scene-rsi-representation-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.assertTrue((HISTORICAL / 'SKILL.md').is_file())

    def config(self, role, library=None, evidence=None, inputs=None):
        return {'role': role, 'library': library, 'inputs': inputs or {}, 'evidence': evidence or [],
                'development_gt': [], 'budget': {'seconds': 20, 'calls': 1, 'cpus': [0], 'port': 19967}}

    def test_acquisition_has_active_learning_but_no_representation_task(self):
        directory = self.root / 'acquisition'
        research.prepare(directory, self.config('acquisition', str(HISTORICAL)))
        prompt = (directory / 'session/inputs/prompt.txt').read_text()
        self.assertNotIn('/app/text_library', prompt)
        self.assertIn('small technical experiments', prompt)
        self.assertIn('No particular function', prompt)
        self.assertTrue((directory / 'session/workspace/library/SKILL.md').is_file())
        self.assertFalse((directory / 'session/workspace/text_library').exists())

    def test_text_role_reads_collected_candidate_from_readonly_evidence(self):
        directory = self.root / 'text'
        before = {str(p.relative_to(HISTORICAL)): p.read_bytes() for p in HISTORICAL.rglob('*') if p.is_file()}
        config = self.config('text_representation', evidence=[str(HISTORICAL)],
                             inputs={'frozen_library': str(HISTORICAL), 'acquisition': {'decision': 'modify'}})
        research.prepare(directory, config)
        index = json.loads((directory / 'inputs/evidence_index.json').read_text())
        selected = index['selections']['evidence'][0]
        self.assertEqual(selected['source'], str(HISTORICAL))
        indexed = next(row for row in index['files'] if row['source'] == str(HISTORICAL / 'SKILL.md'))
        self.assertEqual(indexed['path'], selected['path'] + '/SKILL.md')
        self.assertEqual((directory / indexed['path'].lstrip('/')).read_bytes(), (HISTORICAL / 'SKILL.md').read_bytes())
        invocation = json.loads((directory / 'inputs/invocation.json').read_text())
        self.assertIn('/evidence', [mount['target'] for mount in invocation['session']['readonly_mounts']])
        self.assertNotIn('/development_gt', [mount['target'] for mount in invocation['session']['readonly_mounts']])
        self.assertFalse((directory / 'session/workspace/library').exists())
        prompt = invocation['prompt']
        self.assertIn('absent from the text-only representation', prompt)
        self.assertIn('or conduct another acquisition', prompt.lower())

        def simulated_sdk(**kwargs):
            workspace = Path(kwargs['directory']) / 'workspace'
            write(workspace / 'text_library/capabilities.json', {'engineering_fixture': True})
            (workspace / 'text_library/SKILL.md').write_text('Offline fixture; not an acquired capability.\n')
            write(workspace / 'result.json', {'status': 'prepared', 'engineering_fixture': True})

        with patch.object(research, 'execute', side_effect=simulated_sdk):
            research.run(directory)
        result = json.loads((directory / 'research.json').read_text())
        self.assertEqual(result['output']['status'], 'prepared')
        self.assertTrue((directory / 'session/workspace/text_library/SKILL.md').is_file())
        self.assertFalse((directory / 'candidate').exists())
        after = {str(p.relative_to(HISTORICAL)): p.read_bytes() for p in HISTORICAL.rglob('*') if p.is_file()}
        self.assertEqual(before, after)


if __name__ == '__main__':
    unittest.main()
