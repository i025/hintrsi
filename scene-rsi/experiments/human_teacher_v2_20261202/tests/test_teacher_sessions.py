"""Offline continuity and tool-registration checks; these are not research results."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import anyio

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / 'runtime/harness'
sys.path.insert(0, str(HARNESS))
import isolation


def load_student():
    sdk = types.ModuleType('run_cc_sdk')
    logging = types.ModuleType('logging_utils')
    logging.setup_logging = lambda path: None
    spec = importlib.util.spec_from_file_location('teacher_test_student', HARNESS / 'sdk_student.py')
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {'run_cc_sdk': sdk, 'logging_utils': logging}):
        spec.loader.exec_module(module)
    return module, sdk


class TeacherSessions(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)

    def prior(self):
        previous = self.root / 'previous'
        transcript = previous / 'home/.claude/projects/-app/initial-id.jsonl'
        transcript.parent.mkdir(parents=True)
        transcript.write_text('{"type":"user","message":"previous private history"}\n')
        (previous / 'workspace').mkdir()
        (previous / 'workspace/old_output.txt').write_text('Do not copy this into the new workspace')
        return previous, transcript

    def test_resume_copies_sdk_history_but_not_previous_workspace(self):
        previous, transcript = self.prior()
        session = {'resume_session_id': 'initial-id', 'teacher_history_source': str(previous), 'fork_session': True, 'initial_images': []}
        current = isolation.prepare(self.root / 'current', None, 'Review this round.', session=session)
        copied = current / 'home/.claude/projects/-app/initial-id.jsonl'
        self.assertEqual(copied.read_text(), transcript.read_text())
        self.assertFalse((current / 'workspace/old_output.txt').exists())
        copied.write_text('local fork history')
        self.assertIn('previous private history', transcript.read_text())
        isolation.prepare(current, None, 'Review this round.', session=session)
        self.assertEqual(copied.read_text(), 'local fork history')

    def test_missing_history_is_not_silently_replaced(self):
        with self.assertRaises(FileNotFoundError):
            isolation.prepare(self.root / 'missing', None, 'Review.', session={
                'resume_session_id': 'unknown', 'teacher_history_source': str(self.root / 'previous')})
        with self.assertRaises(ValueError):
            isolation.prepare(self.root / 'fork-only', None, 'Review.', session={'fork_session': True})

    def test_inspection_mounts_and_stable_workspace_keep_readonly_evidence(self):
        source = self.root / 'readonly-scene'
        source.mkdir()
        session = {'workspace_alias': '/teacher/H02/workspace', 'initial_images': [],
                   'readonly_mounts': [{'source': str(source), 'target': '/teacher/H02/student'}],
                   'inspection_tools': {'context': {'workspace': '/teacher/H02/workspace',
                       'student_blend': '/teacher/H02/student/scene.blend', 'max_extra_views': 2,
                       'tool_timeout_seconds': 120, 'render_max_dimension': 640}}}
        current = isolation.prepare(self.root / 'current', None, 'Inspect.', session=session)
        context = json.loads((current / 'inputs/evaluator_context.json').read_text())
        self.assertEqual(context['workspace'], '/teacher/H02/workspace')
        self.assertNotIn('deadline', context)
        argv = isolation.command(current, '/tmp/test-model.sock', 18)
        self.assertIn(['--bind', str(current / 'workspace'), '/teacher/H02/workspace'], [argv[i:i+3] for i in range(len(argv)-2)])
        self.assertIn(['--ro-bind', str(source), '/teacher/H02/student'], [argv[i:i+3] for i in range(len(argv)-2)])
        self.assertIn('/evaluator', argv)
        self.assertEqual(argv[argv.index('--chdir') + 1], '/app')

    def test_default_preparation_has_no_history_or_inspection(self):
        current = isolation.prepare(self.root / 'default', None, 'Hello.', session={'initial_images': []})
        self.assertFalse((current / 'home/.claude').exists())
        self.assertFalse((current / 'inputs/evaluator_context.json').exists())
        self.assertNotIn('/evaluator', isolation.command(current, '/tmp/test.sock'))

    def test_returned_sdk_session_identity_and_fork_rules(self):
        module, _ = load_student()
        self.assertEqual(module.session_identity({}, {'ResultMessage': {'session_id': 'new'}}), 'new')
        self.assertEqual(module.session_identity({'resume_session_id': 'parent'}, {'ResultMessage': {'session_id': 'parent'}}), 'parent')
        self.assertEqual(module.session_identity({'resume_session_id': 'parent', 'fork_session': True}, {'ResultMessage': {'session_id': 'child'}}), 'child')
        self.assertEqual(module.session_identity({'resume_session_id': 'parent'}, {'SystemMessage': {'data': {'session_id': 'parent'}}}), 'parent')
        for session, actual in [({'resume_session_id': 'parent'}, 'different'), ({'resume_session_id': 'parent', 'fork_session': True}, 'parent'), ({'resume_session_id': 'parent'}, None)]:
            with self.assertRaises(RuntimeError):
                module.session_identity(session, {'ResultMessage': {'session_id': actual}})

    def run_adapter(self, session, returned_id='child', exception=False):
        current = self.root / 'adapter'
        for name in ('inputs', 'capture', 'workspace'):
            (current / name).mkdir(parents=True)
        (current / 'inputs/session.json').write_text(json.dumps(session))
        (current / 'inputs/prompt.txt').write_text('Actual review stage prompt')
        (current / 'workspace/reference.png').write_bytes(b'\x89PNG\r\n\x1a\nfixture-image-content')
        (current / 'inputs/images.json').write_text(json.dumps([{'path': '/app/reference.png', 'label': 'REF'}]))
        module, sdk = load_student()
        captured = {}
        def options(cwd, **kwargs):
            captured['creation'] = (cwd, kwargs)
            return types.SimpleNamespace(env={}, hooks=None)
        async def execute(prompt, cwd, options, **kwargs):
            captured.update(options=options, prompt=[item async for item in prompt], execution=kwargs)
            kwargs['metadata']['ResultMessage'] = {'session_id': returned_id, 'is_error': False}
            if exception:
                raise RuntimeError('Controlled offline SDK failure')
        sdk.create_agent_options = options
        sdk.run_agent_execution = execute
        real_path = Path
        def path(value):
            name = str(value)
            for prefix, target in [('/inputs/', 'inputs'), ('/capture/', 'capture'), ('/app/', 'workspace')]:
                if name.startswith(prefix):
                    return current / target / name[len(prefix):]
            return real_path(value)
        server = types.ModuleType('sdk_tools')
        server.make_server = lambda: 'registered fixed six-tool server'
        with patch.object(module, 'Path', path), patch.dict(sys.modules, {'sdk_tools': server}), patch.dict(os.environ, {'SCENE_MAX_MODEL_CALLS': '18'}):
            if exception:
                with self.assertRaisesRegex(RuntimeError, 'Controlled offline'):
                    anyio.run(module.main)
            else:
                anyio.run(module.main)
        return captured, json.loads((current / 'capture/trajs.json').read_text())['metadata']

    def test_resume_keeps_multimodal_prompt_and_native_tools(self):
        captured, metadata = self.run_adapter({'resume_session_id': 'parent', 'fork_session': True,
            'tools': ['Bash', 'Read', 'Write', 'Edit', 'Glob', 'Grep'], 'inspection_tools': {'context': {}},
            'workspace_alias': '/teacher/H01/workspace', 'role': 'teacher'})
        self.assertEqual(captured['creation'], ('/app', {'resume_session_id': 'parent', 'fork_session': True}))
        self.assertTrue(captured['execution']['is_resume'])
        self.assertNotIn('extra_message', captured['execution'])
        content = captured['prompt'][0]['message']['content']
        self.assertEqual(content[0]['text'], 'Actual review stage prompt')
        self.assertEqual(content[-1]['type'], 'image')
        self.assertEqual(content[-1]['source']['media_type'], 'image/png')
        self.assertEqual(captured['options'].tools, ['Bash', 'Read', 'Write', 'Edit', 'Glob', 'Grep'])
        self.assertIn('mcp__checks__*', captured['options'].allowed_tools)
        self.assertIn('/teacher/H01/workspace', captured['options'].add_dirs)
        self.assertEqual(metadata['sdk_session_id'], 'child')
        self.assertEqual(metadata['status'], 'completed')

    def test_sdk_exception_preserves_actual_identity_and_failure(self):
        _, metadata = self.run_adapter({'resume_session_id': 'parent', 'role': 'teacher'}, returned_id='parent', exception=True)
        self.assertEqual(metadata['status'], 'incomplete')
        self.assertEqual(metadata['sdk_session_id'], 'parent')
        self.assertEqual(metadata['resumed_from_session_id'], 'parent')
        self.assertIn('Controlled offline', metadata['error'])

    def test_frozen_tool_session_saves_trusted_records_on_python_exception(self):
        context = self.root / 'context.json'
        context.write_text(json.dumps({'workspace': str(self.root)}))
        capture = self.root / 'trusted.jsonl'
        source = ROOT / 'runtime/human_aligned_evaluator/evaluator'
        script = ('import sys;sys.path.insert(0,sys.argv[1]);from sdk_tools import ToolSession;'
                  's=ToolSession(sys.argv[2],sys.argv[3]);'
                  's.records.append({"id":"E0001","status":"ok","engineering_test":True});'
                  'raise RuntimeError("controlled SDK exception")')
        sdk_python = '/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'
        result = subprocess.run([sdk_python, '-c', script, str(source), str(context), str(capture)], capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('controlled SDK exception', result.stderr.decode())
        self.assertEqual(json.loads(capture.read_text())['id'], 'E0001')



if __name__ == '__main__':
    unittest.main()
