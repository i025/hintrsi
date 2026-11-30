"""Engineering tests for evaluator-produced state evidence; no model calls."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))
from trajectory_execution import state_extractions


class PilotStateInspection(unittest.TestCase):
    def test_original_inspection_and_missing_or_different_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run, evaluation = root / 'run', root / 'evaluation'
            workspace = run / 'workspace'
            copy = evaluation / 'technical/original_copy'
            capture = evaluation / 'technical/original_inspection/capture/original'
            for path in [workspace, copy, capture]:
                path.mkdir(parents=True)
            (workspace / 'scene.blend').write_bytes(b'fixture scene')
            (copy / 'scene.blend').write_bytes(b'fixture scene')
            (capture / 'state.json').write_text('{"fixture": true}')
            facts = {'file': '/app/scene.blend', 'state_file': '/capture/original/state.json',
                     'detailed_state_file': '/capture/original/detailed_state.json'}
            technical = {'scene': {'status': 'completed', 'result': {
                'execution': {'exit_code': 0, 'timeout': False}, 'scene_facts': facts}}}
            manifest = evaluation / 'technical.json'
            manifest.write_text(json.dumps(technical))
            rows = state_extractions(run, [evaluation])
            self.assertEqual([row['path'] for row in rows], [str(capture / 'state.json')])
            self.assertEqual(rows[0]['scene_path'], str(workspace / 'scene.blend'))
            self.assertEqual(rows[0]['origin'], 'independent_posthoc_extraction_not_student_observation')
            (copy / 'scene.blend').write_bytes(b'another scene')
            self.assertEqual(state_extractions(run, [evaluation]), [])
            (copy / 'scene.blend').write_bytes(b'fixture scene')
            technical['scene']['status'] = 'failed'
            manifest.write_text(json.dumps(technical))
            self.assertEqual(state_extractions(run, [evaluation]), [])

    def test_real_historical_inspection(self):
        root = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi/experiments/autonomous_research_resume_20261129/a3_rsi/rounds/R001/branches')
        run, evaluation = root / 'B1', root / 'B1-evaluation'
        if not (evaluation / 'technical.json').is_file():
            self.skipTest('Historical evaluation is not available in this checkout.')
        rows = state_extractions(run, [evaluation])
        names = {Path(row['path']).name for row in rows if row['path']}
        self.assertTrue({'state.json', 'detailed_state.json'} <= names)
        self.assertTrue(all(Path(row['path']).is_file() for row in rows if row['path']))


if __name__ == '__main__':
    unittest.main()
