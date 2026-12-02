"""Engineering tests on real frozen knowledge and a preserved Student delivery."""
import base64
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'runtime/harness'))
import human_aligned_teacher as teacher

OLD = HERE.parent / 'scene-rsi-method-comparison-01'
LIBRARY = HERE / 'runtime/human_aligned_evaluator/capabilities/J-0.1'
STUDENT = OLD / 'terra/study/runs/B00/student'


class TeacherPreparation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name) / 'stage'
        for name in ['inputs', 'seed']:
            (self.directory / name).mkdir(parents=True)
        self.session = {'readonly_mounts': [], 'initial_images': []}

    def tearDown(self):
        self.temp.cleanup()

    def config(self, phase='initial'):
        options = {'phase': phase, 'stage_id': 'initial' if phase == 'initial' else 'terra-r1',
            'scope': {'scene': 'S01', 'branch': 'shared' if phase == 'initial' else 'terra'},
            'knowledge_library': str(LIBRARY), 'reference_image': str(OLD / 'inputs/reference.png')}
        if phase == 'review':
            options['student_run'] = str(STUDENT)
        return {'human_aligned_teacher': options, 'model': 'gpt-6-astra',
                'reasoning_effort': 'medium', 'budget': {'seconds': 1500, 'calls': 18}}

    def prepare(self, configuration):
        return teacher.prepare_teacher(self.directory, configuration, self.session, 'old role prompt')

    def test_initial_loads_two_frozen_knowledge_entries_without_student(self):
        prompt = self.prepare(self.config())
        for name in teacher.KNOWLEDGE_FILES:
            self.assertEqual((self.directory / 'knowledge' / name).read_bytes(), (LIBRARY / name).read_bytes())
            self.assertIn((LIBRARY / name).read_text(), prompt)
        self.assertFalse((self.directory / 'knowledge/workflow.md').exists())
        self.assertNotIn('inspection_tools', self.session)
        self.assertFalse(any(mount['target'].startswith('/student') for mount in self.session['readonly_mounts']))
        self.assertNotIn('No target 3D GT', prompt)
        self.assertIn('explicitly grants', prompt)
        self.assertEqual(self.session['initial_images'][0]['label'], 'Reference image (initial:REF)')
        self.assertTrue(self.session['initial_images'][0]['path'].startswith('/teacher/initial/workspace/'))

    def test_review_snapshots_actual_scene_and_keeps_original_unchanged(self):
        source = STUDENT / 'workspace/scene.blend'
        before = source.read_bytes()
        prompt = self.prepare(self.config('review'))
        self.assertEqual((self.directory / 'student/student.blend').read_bytes(), before)
        self.assertEqual(source.read_bytes(), before)
        context = self.session['inspection_tools']['context']
        self.assertEqual(context['student_blend'], '/student/terra-r1/student.blend')
        self.assertEqual(context['workspace'], '/teacher/terra-r1/workspace')
        self.assertEqual(context['max_extra_views'], 2)
        self.assertEqual(len(self.session['initial_images']), 2)
        self.assertIn('retention_map', prompt)
        self.assertIn('terra-r1:E0001', prompt)
        self.assertFalse((self.directory / 'student/build.py').exists())
        self.assertFalse((self.directory / 'student/initial.blend').exists())

    def test_review_partial_delivery_does_not_make_replacement_render(self):
        student = Path(self.temp.name) / 'empty_student'
        (student / 'workspace').mkdir(parents=True)
        configuration = self.config('review')
        configuration['human_aligned_teacher']['student_run'] = str(student)
        self.prepare(configuration)
        metadata = teacher.load(self.directory / 'teacher.json')
        self.assertEqual(len(metadata['missing']), 2)
        self.assertNotIn('inspection_tools', self.session)
        self.assertEqual(len(self.session['initial_images']), 1)

    def test_initial_rejects_student_and_model_substitution(self):
        configuration = self.config()
        configuration['human_aligned_teacher']['student_run'] = str(STUDENT)
        with self.assertRaisesRegex(ValueError, 'Initial guidance'):
            self.prepare(configuration)
        del configuration['human_aligned_teacher']['student_run']
        configuration['model'] = 'gpt-6.1-terra'
        with self.assertRaisesRegex(ValueError, 'approved'):
            self.prepare(configuration)

    def test_resources_are_explicit_and_cannot_overwrite_scene(self):
        configuration = self.config('review')
        configuration['human_aligned_teacher']['student_resources'] = [
            {'source': str(OLD / 'inputs/reference.png'), 'relative_path': '../outside.png'}]
        with self.assertRaisesRegex(ValueError, 'relative'):
            self.prepare(configuration)

    def test_collection_keeps_absent_outputs_unknown(self):
        self.prepare(self.config('review'))
        record = teacher.collect_teacher(self.directory)
        self.assertEqual(record['diagnostic_coverage'], 'unknown')
        self.assertEqual(record['outputs']['diagnosis.json']['status'], 'missing')
        self.assertFalse(record['trusted_tool_trace_available'])
        self.assertFalse(any(row['delivered'] for row in record['evidence']))
        self.assertEqual(record['evidence'][0]['qualified_id'], 'terra-r1:REF')

    def test_actual_delivery_records_answered_images_and_qualifies_tool_ids(self):
        self.prepare(self.config('review'))
        session = self.directory / 'session'
        workspace = session / 'workspace'
        shutil.copytree(self.directory / 'seed', workspace)
        capture, bridge = session / 'capture', session / 'bridge'
        capture.mkdir()
        bridge.mkdir()
        image = workspace / 'evidence/E0001/render.png'
        image.parent.mkdir()
        image.write_bytes((OLD / 'inputs/reference.png').read_bytes())
        result = {'status': 'ok', 'evidence_id': 'E0001', 'engineering_test': True}
        tool = {'id': 'E0001', 'operation': 'render_view', 'files': ['evidence/E0001/render.png'],
                'diagnostic_image': True, 'status': 'ok', 'result': result}
        (capture / 'trusted_tool_trace.jsonl').write_text(json.dumps(tool) + '\n')
        teacher.write(capture / 'trajs.json', {'trajectories': {'main_agent': json.dumps({'message': {'content': [{'id': 'current-tool-call', 'name': 'mcp__checks__render_view', 'input': {'view': 'overall'}}]}})}})
        image_part = {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(image.read_bytes()).decode()}}
        request = {'request_id': 'engineering-test', 'request': {'messages': [
            {'role': 'user', 'content': [{'type': 'text', 'text': 'Reference image (terra-r1:REF)'}, image_part]},
            {'role': 'user', 'content': [{'type': 'text', 'text': 'Current Student normal-view baseline (BASE)'}, image_part]},
            {'role': 'user', 'content': [{'type': 'text', 'text': 'Current Student normal-view baseline (previous:BASE)'}, image_part]},
            {'role': 'tool', 'tool_call_id': 'current-tool-call', 'content': [{'type': 'text', 'text': json.dumps({'evidence_id': 'E0001', 'status': 'ok', 'result': result})}, image_part]}]}}
        (bridge / 'model_requests.jsonl').write_text(json.dumps(request) + '\n')
        (bridge / 'model_responses.jsonl').write_text(json.dumps({'request_id': 'engineering-test', 'response': {'choices': [{}]}}) + '\n')
        (workspace / 'diagnosis.json').write_text('{"status":"partial","engineering_test":true}')
        record = teacher.collect_teacher(self.directory)
        index = {row['qualified_id']: row for row in record['evidence']}
        self.assertTrue(index['terra-r1:REF']['image_delivered'])
        self.assertTrue(index['terra-r1:E0001']['image_delivered'])
        self.assertFalse(index['terra-r1:BASE']['image_delivered'])
        self.assertEqual(record['diagnostic_coverage'], 'recorded')
        self.assertTrue(record['claims_are_not_independently_validated'])
        self.assertEqual(index['terra-r1:E0001']['visible_paths'], ['/teacher/terra-r1/workspace/evidence/E0001/render.png'])
        # Original-view inspections still deliver actual images, but are not
        # changed-view diagnostics and must not be relabeled as such.
        tool['diagnostic_image'] = False
        (capture / 'trusted_tool_trace.jsonl').write_text(json.dumps(tool) + '\n')
        alternate = self.directory / 'corrected_evidence.json'
        saved = (self.directory / 'human_teacher_evidence.json').read_bytes()
        original_view = teacher.collect_teacher(self.directory, output_path=alternate)
        self.assertEqual((self.directory / 'human_teacher_evidence.json').read_bytes(), saved)
        self.assertTrue(alternate.exists())
        self.assertTrue(original_view['evidence'][-1]['image_delivered'])
        self.assertFalse(original_view['evidence'][-1]['diagnostic_image'])
        self.assertEqual(original_view['diagnostic_coverage'], 'unknown')
        self.assertEqual(original_view['inspection_render_coverage'], 'recorded')
        request['request']['messages'][-1]['tool_call_id'] = 'earlier-stage-call'
        (bridge / 'model_requests.jsonl').write_text(json.dumps(request) + '\n')
        previous_only = teacher.collect_teacher(self.directory)
        self.assertFalse(previous_only['evidence'][-1]['image_delivered'])
        self.assertFalse(previous_only['evidence'][-1]['delivered'])

    def test_partial_and_failed_tool_records_are_preserved(self):
        self.prepare(self.config('review'))
        capture = self.directory / 'session/capture'
        capture.mkdir(parents=True)
        record = {'id': 'E0001', 'operation': 'inspect_scene', 'files': [], 'diagnostic_image': False,
                  'status': 'timeout', 'result': {'status': 'timeout'}}
        (capture / 'trusted_tool_trace.jsonl').write_text(json.dumps(record) + '\n')
        result = teacher.collect_teacher(self.directory)
        self.assertEqual(result['tool_records'][0]['status'], 'timeout')
        self.assertFalse(result['evidence'][-1]['delivered'])
        self.assertEqual(result['diagnostic_coverage'], 'unknown')


if __name__ == '__main__':
    unittest.main()
