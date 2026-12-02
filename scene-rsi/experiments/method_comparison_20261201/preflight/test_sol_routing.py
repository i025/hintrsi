"""Offline engineering checks; no model requests or reconstruction runs."""
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'runtime/harness'), str(ROOT / 'runtime/sdk')]
import codex_cli_bridge as bridge
import run_sdk_session as supervisor
import run_student


class SolRoutingTests(unittest.TestCase):
    def test_real_student_input_retains_selected_model_and_shared_tools(self):
        with tempfile.TemporaryDirectory() as folder:
            parent = Path(folder)
            sessions = []
            for model in ('gpt-6.1-terra', 'gpt-6-astra', 'gpt-6.1-sol'):
                config = {'run_id': model, 'output_directory': str(parent / model),
                          'model': model, 'reference_image': str(ROOT / 'inputs/reference.png'),
                          'capability_library': str(ROOT / 'inputs/K0'),
                          'checkpoint': str(ROOT / 'inputs/initialization'),
                          'round_workflow': {'maximum_reminders': 2},
                          'budget': {'seconds': 900, 'calls': 24, 'cpus': [1, 2, 4, 5], 'port': 39991}}
                source = parent / (model + '.json')
                source.write_text(json.dumps(config))
                run = run_student.prepare(source)
                invocation = json.loads((run / 'inputs/invocation.json').read_text())
                session = invocation['session']
                self.assertEqual((session['model'], session['reasoning_effort']), (model, 'low'))
                self.assertEqual((invocation['seconds'], invocation['calls']), (900, 24))
                self.assertEqual([row['target'] for row in session['readonly_mounts']], ['/sdk', '/capabilities'])
                self.assertEqual(set(path.name for path in (run / 'workspace').iterdir()), {'reference.png', 'initial.blend'})
                self.assertEqual(session['round_workflow'], {'maximum_reminders': 2})
                sessions.append(session)
            self.assertEqual(sessions[0]['tools'], sessions[2]['tools'])

    def test_sol_only_accepted_for_student_or_existing_research_route(self):
        session = {'role': 'student', 'task_kind': 'independent_reconstruction',
                   'model': 'gpt-6.1-sol', 'reasoning_effort': 'low'}
        with patch.object(supervisor, 'prepare', side_effect=RuntimeError('offline_stop_before_services')) as prepare:
            with self.assertRaisesRegex(RuntimeError, 'offline_stop_before_services'):
                supervisor.execute('/unused', None, '', session=session)
            prepare.assert_called_once()
        for model, effort in [('gpt-6.1-sol', 'low'), ('gpt-6.1-terra', 'medium')]:
            with self.assertRaises(ValueError):
                supervisor.execute('/unused', None, '', session={'role': 'evaluator',
                    'task_kind': 'independent_rgb_evaluation', 'model': model, 'reasoning_effort': effort})
        with patch.object(supervisor, 'prepare', side_effect=RuntimeError('offline_stop_before_services')):
            with self.assertRaisesRegex(RuntimeError, 'offline_stop_before_services'):
                supervisor.execute('/unused', None, '', session={'role': 'evaluator',
                    'task_kind': 'independent_rgb_evaluation', 'model': 'gpt-6.1-terra', 'reasoning_effort': 'low'})

    def test_cli_command_uses_exact_model_and_existing_sdk_tool_boundary(self):
        command = bridge.default_command('low', 'gpt-6.1-sol')
        self.assertEqual(command[command.index('--model') + 1], 'gpt-6.1-sol')
        self.assertIn('model_reasoning_effort="low"', command)
        self.assertIn('features.shell_tool=false', command)
        self.assertIn('features.view_image=false', command)
        self.assertFalse(any(value.startswith('model_catalog_json=') for value in command))
        default = bridge.default_command()
        self.assertEqual(default[default.index('--model') + 1], 'gpt-6.1-terra')

    def test_actual_reference_bytes_become_image_attachment_not_text_description(self):
        raw = (ROOT / 'inputs/reference.png').read_bytes()
        url = 'data:image/png;base64,' + base64.b64encode(raw).decode()
        messages = [{'role': 'user', 'content': [{'type': 'image_url', 'image_url': {'url': url}}]}]
        with tempfile.TemporaryDirectory() as folder:
            converted, attachments = bridge.image_messages(messages, Path(folder))
            self.assertEqual(len(attachments), 1)
            self.assertEqual(attachments[0]['media_type'], 'image/png')
            self.assertEqual(Path(attachments[0]['path']).read_bytes(), raw)
            self.assertEqual(converted[0]['content'][0]['type'], 'sdk_image_attachment')


if __name__ == '__main__':
    unittest.main()
