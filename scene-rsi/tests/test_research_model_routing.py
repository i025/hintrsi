"""Offline research-model routing checks; no model or network is used."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'sdk')]
import codex_cli_bridge as bridge
import run_research_agent as research
import run_sdk_session as supervisor


class ResearchModelRouting(unittest.TestCase):
    def test_research_session_carries_selected_model_and_default(self):
        with tempfile.TemporaryDirectory() as temp:
            for model in ('gpt-6.2-astra', 'gpt-6.1-terra'):
                config = {'role': 'ctcd', 'inputs': {}, 'model': model, 'reasoning_effort': 'medium',
                          'budget': {'seconds': 600, 'calls': 8, 'cpus': [1], 'port': 20001}}
                path = research.prepare(Path(temp) / model, config)
                invocation = json.loads((path / 'inputs/invocation.json').read_text())
                self.assertEqual(invocation['session']['model'], model)
                record = json.loads((path / 'research.json').read_text())
                self.assertEqual(record['requested_model'], model)
                self.assertIsNone(record['backend_reported_model'])
            config.pop('model')
            path = research.prepare(Path(temp) / 'default', config)
            self.assertEqual(json.loads((path / 'inputs/invocation.json').read_text())['session']['model'], 'gpt-6.1-terra')

    def test_student_cannot_upgrade_model(self):
        with self.assertRaises(ValueError):
            supervisor.execute('/unused', None, '', session={'role': 'student', 'model': 'gpt-6.2-astra'})

    def test_supervisor_dispatches_configured_model(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ('proxy',):
                (root / name).mkdir()
            commands = []
            class Process:
                def poll(self): return 1
            def popen(argv, **kwargs):
                commands.append(argv)
                return Process()
            class Socket:
                def __enter__(self): return self
                def __exit__(self, *args): pass
                def connect_ex(self, address): return 1
            def copy_auth(source, destination):
                Path(destination).write_text('{}')
            with patch.object(supervisor, 'prepare', return_value=root), \
                 patch.object(supervisor.shutil, 'copyfile', side_effect=copy_auth), \
                 patch.object(supervisor.subprocess, 'Popen', side_effect=popen), \
                 patch.object(supervisor.socket, 'socket', return_value=Socket()), \
                 patch.object(supervisor.signal, 'signal'):
                with self.assertRaisesRegex(RuntimeError, 'service exited'):
                    supervisor.execute(root, None, '', session={'task_kind': 'research_ctcd',
                        'model': 'gpt-6.2-astra', 'reasoning_effort': 'medium'})
            command = commands[0]
            self.assertEqual(command[command.index('--model') + 1], 'gpt-6.2-astra')
            self.assertIn('openai/gpt-6.2-astra', (root / 'proxy.yaml').read_text())
            state = json.loads((root / 'status.json').read_text())
            self.assertEqual(state['requested_model'], 'gpt-6.2-astra')
            self.assertIsNone(state['backend_reported_model'])

    def test_cli_request_and_backend_report_are_distinct(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fake = root / 'codex'
            fake.write_text('''#!/usr/bin/env python3
import json, pathlib, sys
out = sys.argv[sys.argv.index("--output-last-message") + 1]
pathlib.Path(out).write_text(json.dumps({"content": "offline fixture", "tool_calls": []}))
print(json.dumps({"type": "thread.started", "thread_id": "offline"}))
print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 1, "output_tokens": 2}}))
''')
            fake.chmod(0o755)
            async def request():
                instance = bridge.CodexBridge(root / 'run', effort='medium', model='gpt-6.2-astra')
                instance.command[0] = str(fake)
                response = await instance.chat({'model': 'default_model', 'messages': [], 'tools': []})
                record = json.loads((root / 'run/model_requests.jsonl').read_text())
                answer = json.loads((root / 'run/model_responses.jsonl').read_text())
                command = json.loads((root / 'run' / record['request_id'] / 'command.json').read_text())
                self.assertEqual(command[command.index('--model') + 1], 'gpt-6.2-astra')
                self.assertFalse(any('model_catalog_json=' in item for item in command))
                self.assertEqual(record['requested_model'], 'default_model')
                self.assertEqual(record['cli_requested_model'], 'gpt-6.2-astra')
                self.assertIsNone(record['actual_model'])
                self.assertIsNone(answer['backend_reported_model'])
                self.assertEqual(response['model'], 'gpt-6.2-astra')
                self.assertIn('not evidence', answer['response_model_meaning'])
            asyncio.run(request())
            default = bridge.default_command()
            self.assertEqual(default[default.index('--model') + 1], 'gpt-6.1-terra')
            self.assertTrue(any('model_catalog_json=' in item for item in default))

    def test_explicit_backend_model_is_recorded_and_mismatch_stops(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fake = root / 'codex'
            fake.write_text('''#!/usr/bin/env python3
import json, pathlib, sys
out = sys.argv[sys.argv.index("--output-last-message") + 1]
pathlib.Path(out).write_text(json.dumps({"content": "offline fixture", "tool_calls": []}))
reported = pathlib.Path(sys.argv[0]).with_name("reported_model").read_text()
print(json.dumps({"type": "thread.started", "thread_id": "offline", "model": reported}))
print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 1, "output_tokens": 2}}))
''')
            fake.chmod(0o755)
            async def request(reported, directory):
                (root / 'reported_model').write_text(reported)
                instance = bridge.CodexBridge(root / directory, model='gpt-6.2-astra')
                instance.command[0] = str(fake)
                return await instance.chat({'model': 'default_model', 'messages': [], 'tools': []})
            asyncio.run(request('gpt-6.2-astra', 'matching'))
            answer = json.loads((root / 'matching/model_responses.jsonl').read_text())
            self.assertEqual(answer['backend_reported_model'], 'gpt-6.2-astra')
            with self.assertRaises(bridge.CodexBridgeError) as error:
                asyncio.run(request('gpt-6.1-terra', 'mismatch'))
            self.assertEqual(error.exception.code, 'model_mismatch')


if __name__ == '__main__':
    unittest.main()
