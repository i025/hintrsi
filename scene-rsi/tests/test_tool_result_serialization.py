import json
import tempfile
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'harness'))
from trajectory_execution import execution_evidence, sdk_events


class ToolResultSerializationTest(unittest.TestCase):
    def exercise(self, tool_result):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            capture = run / 'capture'
            blender = capture / 'blender_1'
            blender.mkdir(parents=True)
            messages = [
                {'message': {'content': [{'id': 'a', 'name': 'Bash', 'input': {'command': 'blender --python-expr test'}}]}},
                {'message': {'content': [{'tool_use_id': 'a', 'content': 'actual stdout'}], 'tool_use_result': tool_result}},
            ]
            (capture / 'trajs.json').write_text(json.dumps({'trajectories': {'main_agent': '\n'.join(map(json.dumps, messages))}}))
            (blender / 'command.json').write_text(json.dumps({'argv': ['blender', '--python-expr', 'test'], 'cwd': '/app'}))
            (blender / 'result.json').write_text(json.dumps({'exit_code': 0}))
            (blender / 'stdout.log').write_text('actual stdout')
            tools, _, _ = sdk_events(run, 'T')
            evidence = execution_evidence(run, 'T', None, [])
            return tools, evidence['executions'][0]

    def test_string_result_is_unknown_not_stdout(self):
        tools, execution = self.exercise('actual stdout')
        self.assertIsNone(tools[0]['results'][0]['interrupted'])
        self.assertIsNone(execution['sdk_tool_id'])
        self.assertEqual(execution['sdk_link_status'], 'unknown_or_ambiguous')

    def test_dict_result_preserves_interrupted_and_stdout(self):
        tools, execution = self.exercise({'stdout': 'actual stdout', 'interrupted': True})
        self.assertIs(tools[0]['results'][0]['interrupted'], True)
        self.assertEqual(execution['sdk_tool_id'], tools[0]['id'])
        self.assertEqual(execution['sdk_link_status'], 'unique_recorded_stdout_match')

    def test_missing_result_is_unknown(self):
        tools, execution = self.exercise(None)
        self.assertIsNone(tools[0]['results'][0]['interrupted'])
        self.assertIsNone(execution['sdk_tool_id'])


if __name__ == '__main__':
    unittest.main()
