"""Minimal real Sol multimodal SDK check, separate from reconstruction experiments."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'runtime/harness')]
from global_budget import GlobalBudget
from run_sdk_session import execute

SESSION = {'role': 'student', 'task_kind': 'independent_reconstruction',
           'model': 'gpt-6.1-sol', 'reasoning_effort': 'low', 'tools': ['Read', 'Write'],
           'initial_images': [{'path': '/app/reference.png', 'label': 'Engineering preflight image'}],
           'hint_enabled': False, 'persistent_capability_enabled': False, 'online_teacher_enabled': False}
PROMPT = ('This is a small engineering interface check, not a reconstruction task. '
          'Use Read to inspect /app/reference.png, then use Write to save /app/interface.json '
          'with three short observations about visible colors or shapes. Do not reconstruct '
          'a scene or access any other files. Finish after the file is written.')


def collect(directory):
    def records(name):
        path = directory / 'bridge' / name
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []

    requests = []
    for request in records('model_requests.jsonl'):
        path = directory / 'bridge' / request['request_id']
        command = json.loads((path / 'command.json').read_text()) if (path / 'command.json').is_file() else []
        images = json.loads((path / 'image_attachments.json').read_text()) if (path / 'image_attachments.json').is_file() else []
        requests.append({key: request.get(key) for key in
                         ['request_id', 'timestamp', 'requested_model', 'cli_requested_model',
                          'actual_model', 'backend_reported_model', 'reasoning_effort']})
        requests[-1].update(command_file=str(path / 'command.json'),
                            cli_model=command[command.index('--model') + 1] if '--model' in command else None,
                            image_attachments=images)
    status = directory / 'status.json'
    report = {'kind': 'engineering_preflight_not_research', 'session': SESSION,
              'seconds': 180, 'calls': 3, 'cpus': [1, 2, 4, 5], 'port': 39991,
              'supervisor': json.loads(status.read_text()) if status.is_file() else None,
              'requests': requests, 'usage': records('token_usage.jsonl'),
              'responses': str(directory / 'bridge/model_responses.jsonl'),
              'sdk_trajectory': str(directory / 'capture/trajs.json'),
              'student_output': str(directory / 'workspace/interface.json'),
              'output_exists': (directory / 'workspace/interface.json').is_file(),
              'limitations': 'Requested model and CLI arguments do not prove an unreported backend identity. Image attachments and actual tool results require inspection.'}
    (directory.parent / 'sol-interface-record.json').write_text(json.dumps(report, indent=2) + '\n')


def main():
    directory = ROOT / 'preflight/sol-session'
    if directory.exists():
        raise FileExistsError('Keep the existing engineering attempt; do not overwrite it.')
    budget = ROOT / 'preflight/sol-budget.json'
    GlobalBudget(budget, calls=3, tokens=300000, reserved_calls=0, reserved_tokens=0)
    os.environ['SCENE_RSI_GLOBAL_BUDGET'] = str(budget)
    os.environ['SCENE_RSI_BUDGET_CONDITION'] = 'sol_interface_preflight'
    os.environ['SCENE_RSI_BUDGET_PURPOSE'] = 'engineering_preflight'
    try:
        execute(directory, ROOT / 'inputs/reference.png', PROMPT, seconds=180, calls=3,
                cpus=[1, 2, 4, 5], port=39991, session=SESSION)
    finally:
        collect(directory)


if __name__ == '__main__':
    main()
