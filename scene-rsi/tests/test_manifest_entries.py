"""Existing capability manifest layouts are not evidence of runtime use."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))
from rsi_evidence import manifest_entries


class ManifestEntries(unittest.TestCase):
    def test_all_historical_library_shapes_resolve_modules_and_entries(self):
        base = ROOT / 'experiments/experiment_03a_capability_acquisition/libraries'
        for name in ('A1', 'A2', 'A3', 'A4', 'A5'):
            with self.subTest(library=name):
                library = base / name
                rows = manifest_entries(json.loads((library / 'capabilities.json').read_text()))
                self.assertTrue(rows)
                self.assertTrue(all(module and entry and (library / module).is_file() for module, entry in rows))


if __name__ == '__main__':
    unittest.main()
