"""Offline contracts for research effort from role configuration to CLI invocation."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'sdk')]
import codex_cli_bridge as bridge
import run_research_agent as research
import run_sdk_session as supervisor


class ReasoningEffort(unittest.TestCase):
    def test_research_preparation_and_default(self):
        with tempfile.TemporaryDirectory() as temp:
            for effort in ('low', 'medium', 'high'):
                config = {'role': 'alignment', 'inputs': {}, 'budget': {
                    'seconds': 600, 'calls': 40, 'cpus': [1], 'port': 20001},
                    'reasoning_effort': effort}
                directory = research.prepare(Path(temp) / effort, config)
                invocation = json.loads((directory / 'inputs/invocation.json').read_text())
                self.assertEqual(invocation['session']['reasoning_effort'], effort)
                self.assertEqual(json.loads((directory / 'research.json').read_text())['reasoning_effort'], effort)
            config.pop('reasoning_effort')
            directory = research.prepare(Path(temp) / 'default', config)
            self.assertEqual(json.loads((directory / 'inputs/invocation.json').read_text())['session']['reasoning_effort'], 'low')
            config['reasoning_effort'] = 'extreme'
            with self.assertRaises(ValueError):
                research.prepare(Path(temp) / 'invalid', config)

    def test_student_and_evaluation_cannot_request_high(self):
        for role in ('student', 'visual_evaluation'):
            with self.assertRaises(ValueError):
                supervisor.execute('/unused', None, '', session={'role': role, 'reasoning_effort': 'high'})
        with self.assertRaises(ValueError):
            supervisor.execute('/unused', None, '', session={'reasoning_effort': 'xhigh', 'task_kind': 'research_ctcd'})

    def test_real_subprocess_arguments_and_request_log_are_per_instance(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fake = root / 'fake_codex'
            fake.write_text('''#!/usr/bin/env python3
import json, pathlib, sys
out = sys.argv[sys.argv.index("--output-last-message") + 1]
pathlib.Path(out).write_text(json.dumps({"content": "offline test", "tool_calls": []}))
print(json.dumps({"type": "thread.started", "thread_id": "offline"}))
print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 1, "output_tokens": 1}}))
''')
            fake.chmod(0o755)

            async def make_request(effort):
                instance = bridge.CodexBridge(root / effort, effort=effort)
                instance.command[0] = str(fake)
                response = await instance.chat({'model': 'default_model', 'messages': [], 'tools': []})
                self.assertEqual(response['model'], 'gpt-6.1-terra')
                request = json.loads((root / effort / 'model_requests.jsonl').read_text().splitlines()[0])
                command = json.loads((root / effort / request['request_id'] / 'command.json').read_text())
                self.assertIn('model_reasoning_effort=' + json.dumps(effort), command)
                self.assertEqual(request['reasoning_effort'], effort)
                self.assertEqual(request['cli_requested_model'], 'gpt-6.1-terra')
                self.assertIsNone(request['actual_model'])

            async def concurrent():
                await asyncio.gather(*(make_request(value) for value in ('low', 'medium', 'high')))
            asyncio.run(concurrent())
        with self.assertRaises(ValueError):
            bridge.default_command('max')


if __name__ == '__main__':
    unittest.main()
