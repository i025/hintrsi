"""Posthoc inspection forwarding; synthetic cases only."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
import run_rsi as rsi


class PosthocEvidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='states-inspection-')
        self.addCleanup(temp.cleanup)
        self.role = Path(temp.name)
        self.scene = self.role / 'student-scene.blend'
        self.scene.write_text('synthetic saved scene')
        self.capture = self.role / 'session/capture/blender_1'
        self.posthoc = self.role / 'session/workspace/posthoc'
        self.inputs = self.role / 'inputs'
        for path in [self.capture, self.posthoc, self.inputs]:
            path.mkdir(parents=True)
        (self.role / 'input.json').write_text(json.dumps({'gt_authorized': False, 'development_gt': []}))
        self.guest_scene = '/evidence/001/scene.blend'
        self.guest_output = '/app/posthoc/R1-S1.json'
        self.index = {'files': [{'path': self.guest_scene, 'source': str(self.scene), 'available': True, 'scope': 'evidence'}]}
        self.save_index()
        self.command = {'argv': ['-b', '--python', '/inspection/inspect_scene.py', '--',
                                 '--input', self.guest_scene, '--output', self.guest_output]}
        (self.capture / 'command.json').write_text(json.dumps(self.command))
        (self.capture / 'result.json').write_text(json.dumps({'exit_code': 0}))
        (self.capture / 'stdout.log').write_text('Read blend: "' + self.guest_scene + '"\n')
        (self.posthoc / 'R1-S1.json').write_text(json.dumps({'file': self.guest_scene, 'objects': []}))
        self.catalog = [{'id': 'R1', 'scene_states': [{'id': 'R1-S1', 'path': str(self.scene)}]}]
        self.output = {'states': [{'id': 'S', 'trajectory_id': 'R1', 'evidence_ids': ['R1-S1'],
                                   'posthoc_extraction': {'path': self.guest_output}}], 'transitions': []}

    def save_index(self):
        (self.inputs / 'evidence_index.json').write_text(json.dumps(self.index))

    def run_link(self, output=None):
        return rsi.states_posthoc_evidence(output or self.output, self.catalog, self.role)

    def test_valid_query_forwards_only_referenced_json_without_mutating_input(self):
        previous = copy.deepcopy(self.output)
        (self.posthoc / 'extra.json').write_text('{}')
        result, sources, owners = self.run_link()
        self.assertEqual(self.output, previous)
        self.assertEqual(sources[0], str(self.posthoc / 'R1-S1.json'))
        self.assertEqual(owners[sources[0]], ['R1'])
        self.assertEqual(owners[str(self.capture / 'command.json')], ['R1'])
        self.assertEqual(set(sources[1:]), {str(self.capture / n) for n in ['command.json', 'result.json', 'stdout.log']})
        entry = result['states'][0]['posthoc_extraction']
        self.assertEqual(entry['state_agent_path'], self.guest_output)
        self.assertEqual(entry['path'], sources[0])
        self.assertIn('not student observation', entry['origin'])
        self.assertEqual(entry['source_scene'], str(self.scene))
        self.assertEqual(entry['forwarding'], 'forwarded')

    def test_same_output_from_two_trajectory_states_records_conflicting_owners(self):
        self.catalog.append({'id': 'R2', 'scene_states': [{'id': 'R2-S1', 'path': str(self.scene)}]})
        second = copy.deepcopy(self.output['states'][0])
        second.update(id='S2', trajectory_id='R2', evidence_ids=['R2-S1'])
        self.output['states'].append(second)
        _, sources, owners = self.run_link()
        self.assertEqual(owners[sources[0]], ['R1', 'R2'])

    def test_gt_or_unapproved_scene_is_not_forwarded(self):
        self.index['files'][0]['scope'] = 'development_gt'
        self.save_index()
        self.assertEqual(self.run_link()[1], [])
        self.index['files'][0]['scope'] = 'evidence'
        self.index['files'][0]['source'] = str(self.role / 'another.blend')
        self.save_index()
        self.assertEqual(self.run_link()[1], [])
        (self.role / 'input.json').write_text(json.dumps({'gt_authorized': True, 'development_gt': ['secret']}))
        self.assertEqual(self.run_link()[1], [])

    def test_failed_query_and_mismatched_result_are_not_forwarded(self):
        (self.capture / 'result.json').write_text(json.dumps({'exit_code': 1}))
        rejected, paths, owners = self.run_link()
        self.assertEqual(paths, [])
        self.assertEqual(rejected['states'][0]['posthoc_extraction']['forwarding'], 'not_forwarded')
        self.assertIsNone(rejected['states'][0]['posthoc_extraction']['path'])
        (self.capture / 'result.json').write_text(json.dumps({'exit_code': 0}))
        (self.posthoc / 'R1-S1.json').write_text(json.dumps({'file': '/development_gt/scene.blend'}))
        self.assertEqual(self.run_link()[1], [])

    def test_zero_exit_with_python_syntax_error_is_not_forwarded(self):
        (self.capture / 'stderr.log').write_text('SyntaxError: invalid syntax\n')
        self.assertEqual(self.run_link()[1], [])

    def test_script_needs_python_flag_and_arguments_must_exist(self):
        self.command['argv'] = ['-b', '/inspection/inspect_scene.py', '--input', self.guest_scene,
                                '--output', self.guest_output]
        (self.capture / 'command.json').write_text(json.dumps(self.command))
        self.assertEqual(self.run_link()[1], [])
        self.command['argv'] = ['-b', '--python', '/inspection/inspect_scene.py', '--input']
        (self.capture / 'command.json').write_text(json.dumps(self.command))
        self.assertEqual(self.run_link()[1], [])

    def test_path_traversal_and_symlink_are_not_forwarded(self):
        altered = copy.deepcopy(self.output)
        altered['states'][0]['posthoc_extraction']['path'] = '/app/posthoc/../../private.json'
        self.assertEqual(self.run_link(altered)[1], [])
        (self.posthoc / 'R1-S1.json').unlink()
        (self.posthoc / 'R1-S1.json').symlink_to(self.scene)
        self.assertEqual(self.run_link()[1], [])

    def test_unreferenced_scene_is_not_forwarded(self):
        altered = copy.deepcopy(self.output)
        altered['states'][0]['evidence_ids'] = ['R1-other']
        self.assertEqual(self.run_link(altered)[1], [])

    def test_free_text_posthoc_preserved_as_unverified_explanation(self):
        altered = copy.deepcopy(self.output)
        text = 'Image visually inspected for this annotation; no Blender scene query was possible.'
        altered['states'][0]['posthoc_extraction'] = text
        result, paths, owners = self.run_link(altered)
        self.assertEqual(result['states'][0]['posthoc_extraction'], text)
        self.assertEqual(paths, [])
        self.assertEqual(owners, {})

    def test_actual_states_output_from_interrupted_pilot(self):
        path = Path('/srv/lab-disks/disk2/users/xymo/Documents/Codex/2026-11-18/'
                    'files-mentioned-by-the-user-hint/scene-rsi-pilot-private/studies/U/'
                    'rounds/R001/research/states/research.json')
        if not path.is_file():
            self.skipTest('Pilot States output is not available.')
        output = json.loads(path.read_text())['output']
        self.assertTrue(any(isinstance(state.get('posthoc_extraction'), str) for state in output['states']))
        linked, paths, owners = self.run_link(output)
        self.assertEqual(linked, output)
        self.assertEqual(paths, [])
        self.assertEqual(owners, {})

if __name__ == '__main__':
    unittest.main()
