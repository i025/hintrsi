"""Real saved trajectories and explicitly synthetic missing-record cases, no model calls."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'harness'))
from rsi_evidence import trajectory_catalog
from trajectory_execution import link_semantic_evidence
from run_capability_acquisition import write

NATURAL = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1'
EXPLORATION = ROOT / 'experiments/experiment_02_teacher_guided_exploration/runs'


class StateEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.natural, cls.checkpoint, cls.candidates, cls.failed = trajectory_catalog([
            NATURAL, EXPLORATION / 'S01-E3-R1', EXPLORATION / 'S02-E4-R1', EXPLORATION / 'S03-E4-R1'])

    def test_version_query_and_two_rebuilds_are_distinct_from_incremental_loads(self):
        version, first, second = self.natural['executions']
        self.assertEqual(version['invocation_kind'], 'version_query')
        self.assertEqual(version['saved_state_ids'], [])
        self.assertIsNone(version['state_before'])
        self.assertNotEqual(first['sdk_tool_id'], second['sdk_tool_id'])
        for execution in [first, second]:
            self.assertIsNone(execution['state_before'])
            self.assertEqual(execution['loaded_inputs'], [])
            selected = [row for row in execution['source_versions'] if row['role'] == 'command_script']
            self.assertEqual(len(selected), 1)
            self.assertIn('object.delete(', selected[0]['file_operations_in_source'][0]['text'])
        self.assertEqual(second['previous_saved_state_ids'], first['produced_scene_ids'])

    def test_extractions_bind_exact_saved_files_and_exclude_evaluator_regeneration(self):
        states = self.natural['scene_states']
        records = [row for state in states for row in state['structured_records']]
        self.assertEqual(len(records), 4)
        for row in records:
            self.assertTrue(row['opened'])
            self.assertTrue(Path(row['path']).is_file())
            self.assertNotIn('regenerated_state', row['path'])
        backup = next(state for state in states if state['role'] == 'backup')
        earlier = self.natural['executions'][1]['produced_scene_ids'][0]
        self.assertIn(earlier, backup['identical_saved_artifact_ids'])
        self.assertNotIn(backup['id'], self.natural['executions'][2]['produced_scene_ids'])

    def test_student_render_observations_match_actual_returned_image_bytes(self):
        first, second = self.natural['student_observations']
        self.assertEqual(first['matching_render_ids'], self.natural['executions'][1]['render_ids'])
        self.assertEqual(second['matching_render_ids'], self.natural['executions'][2]['render_ids'])
        self.assertTrue(first['model_attachment_ids'])
        self.assertTrue(second['model_attachment_ids'])
        self.assertNotIn('_bytes', first)

    def test_checkpoint_has_own_provenance_and_diagnostics_do_not_create_states(self):
        initial = next(row for row in self.checkpoint['scene_states'] if row['role'] == 'initial_checkpoint')
        self.assertEqual(initial['path'], self.checkpoint['initial_checkpoint'] + '/scene.blend')
        self.assertTrue(initial['equivalent_state_record_ids'])
        first = self.checkpoint['executions'][0]
        self.assertIn(initial['id'], first['previous_saved_state_ids'])
        self.assertIsNone(first['state_before'])
        for diagnostic in self.checkpoint['executions'][1:]:
            self.assertEqual(diagnostic['produced_scene_ids'], [])
            self.assertEqual(diagnostic['loaded_inputs'][0]['runtime_path'], '/app/scene.blend')
        last_observation = self.checkpoint['student_observations'][-1]
        self.assertEqual(last_observation['runtime_path'], '/tmp/chair_side_check.png')
        self.assertEqual(last_observation['matching_render_ids'], [])
        self.assertTrue(last_observation['model_attachment_ids'])

    def test_multiple_candidates_are_unspecified_artifacts_not_state_chain(self):
        other = [row for row in self.candidates['scene_states'] if row['role'] == 'other_scene_role_unknown']
        self.assertGreaterEqual(len(other), 7)
        self.assertTrue(self.candidates['executions'][1]['sdk_tool_id'])
        self.assertEqual(self.candidates['executions'][1]['sdk_link_status'], 'unique_declared_script_or_version_match')
        for execution in self.candidates['executions']:
            if not execution['loaded_inputs']:
                self.assertIsNone(execution['state_before'])
        retained = next(row for row in self.candidates['scene_states'] if row['role'] == 'retained_delivery')
        self.assertTrue(retained['identical_saved_artifact_ids'])

    def test_python_errors_with_zero_exit_and_missing_results_are_preserved(self):
        failures = [row for row in self.failed['executions'] if row['python_traceback_recorded']]
        self.assertEqual(len(failures), 2)
        for execution in failures:
            self.assertEqual(execution['execution_result']['exit_code'], 0)
            self.assertEqual(execution['produced_scene_ids'], [])
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary)
            write(run / 'capture/blender_001/command.json', {'argv': ['--python', '/app/missing.py']})
            row = trajectory_catalog([run])[0]
            self.assertEqual(row['executions'][0]['status'], 'unknown')
            self.assertEqual(row['scene_states'], [])

    def test_invalid_wrong_trajectory_or_unrelated_state_references_stay_uncertain(self):
        output = {'states': [{'id': 's', 'trajectory_id': 'R1', 'evidence_ids': ['R1-FINAL']}],
            'transitions': [{'id': 't', 'trajectory_id': 'R1', 'before': 's', 'after': 's',
                             'evidence_ids': ['R1-X1', 'unavailable-id']}], 'limitations': 'ENGINEERING TEST ONLY'}
        original = copy.deepcopy(output)
        result = link_semantic_evidence(output, [self.natural])
        self.assertEqual(output, original)
        self.assertEqual(result['states'][0]['evidence_linkage']['status'], 'references_resolved_semantics_unverified')
        self.assertEqual(result['transitions'][0]['evidence_linkage']['status'], 'uncertain')
        self.assertIn('unavailable-id', result['transitions'][0]['evidence_linkage']['unresolved_ids'])
        output['states'][0]['trajectory_id'] = 'R2'
        self.assertEqual(link_semantic_evidence(output, [self.natural])['states'][0]['evidence_linkage']['status'], 'uncertain')

    def test_engineering_load_save_case_and_intervening_shell_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary)
            checkpoint = run / 'checkpoint'
            checkpoint.mkdir()
            (checkpoint / 'scene.blend').write_bytes(b'ENGINEERING TEST ONLY INITIAL')
            capture = run / 'capture/blender_001'
            write(capture / 'command.json', {'argv': ['-b', '/app/scene.blend', '--python', '/app/edit.py'], 'cwd': '/app'})
            write(capture / 'result.json', {'exit_code': 0, 'saved_artifacts': ['scene.blend']})
            (capture / 'stdout.log').write_text('Read blend: "/app/scene.blend"\nSaved as "scene.blend"\n')
            artifacts = capture / 'artifacts'
            artifacts.mkdir()
            (artifacts / 'scene.blend').write_bytes(b'ENGINEERING TEST ONLY CHANGED')
            def events(copy_first):
                lines = []
                if copy_first:
                    lines += [{'type': 'assistant', 'message': {'content': [{'id': 'copy', 'name': 'Bash',
                        'input': {'command': 'cp /app/other.blend /app/scene.blend'}}]}},
                        {'type': 'user', 'message': {'content': [{'tool_use_id': 'copy', 'content': '', 'is_error': False}]}}]
                lines += [{'type': 'assistant', 'message': {'content': [{'id': 'execute', 'name': 'Bash',
                    'input': {'command': 'blender -b /app/scene.blend --python /app/edit.py'}}]}},
                    {'type': 'user', 'message': {'content': [{'tool_use_id': 'execute', 'is_error': False}],
                     'tool_use_result': {'stdout': (capture / 'stdout.log').read_text()}}}]
                write(run / 'capture/trajs.json', {'trajectories': {'main_agent': '\n'.join(json.dumps(line) for line in lines)}})
            events(False)
            row = trajectory_catalog([run])[0]
            self.assertEqual(row['executions'][0]['state_before'], 'R1-INITIAL')
            self.assertEqual(len(row['executions'][0]['produced_scene_ids']), 1)
            events(True)
            row = trajectory_catalog([run])[0]
            self.assertIsNone(row['executions'][0]['state_before'])
            self.assertTrue(row['executions'][0]['loaded_inputs'][0]['intervening_file_operation_tool_ids'])
            events(False)
            trajectory = json.loads((run / 'capture/trajs.json').read_text())
            trajectory['trajectories']['main_agent'] = trajectory['trajectories']['main_agent'].replace(
                'blender -b /app/scene.blend', 'cp /app/other.blend /app/scene.blend && blender -b /app/scene.blend')
            write(run / 'capture/trajs.json', trajectory)
            self.assertIsNone(trajectory_catalog([run])[0]['executions'][0]['state_before'])

    def test_controller_preserves_raw_states_and_passes_qualified_refs_to_alignment(self):
        sys.path.insert(0, str(ROOT / 'tests'))
        from rsi_fixture import configuration, OfflineController, LABEL
        import run_rsi
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = configuration(root / 'study')
            config.update(evidence=[], trajectory_limit=1, use_history=False, initial_library=None, without_library=True)
            config['limits'].update(rounds=1)
            config['mechanisms']['experience'] = 'natural_multiple'
            write(root / 'input.json', config)
            directory = run_rsi.prepare(root / 'input.json')
            OfflineController(directory).run()
            research = directory / 'rounds/R001/research'
            raw = json.loads((research / 'states/research.json').read_text())['output']
            linked = json.loads((research / 'states/evidence_linkage.json').read_text())
            alignment = json.loads((research / 'alignment/inputs/research.json').read_text())
            self.assertNotIn('evidence_linkage', raw['states'][0])
            self.assertEqual(alignment['states'], linked)
            self.assertEqual(linked['states'][0]['evidence_linkage']['status'], 'uncertain')
            self.assertIn('SYNTHETIC', linked['states'][0]['id'])
            self.assertEqual(alignment['trajectories'][0]['run'], str(NATURAL))

    def test_every_fact_id_is_unique_and_points_to_an_actual_file_when_present(self):
        for row in [self.natural, self.checkpoint, self.candidates, self.failed]:
            facts = row['evidence_records']
            self.assertEqual(len(facts), len({fact['id'] for fact in facts}))
            for fact in facts:
                if fact['path']:
                    self.assertTrue(Path(fact['path']).is_file(), fact)


if __name__ == '__main__':
    unittest.main()
