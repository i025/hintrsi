"""Record and enforce the shared inspect/revise/select contract, without judging scenes."""
import json
from pathlib import Path
import shutil
import time


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))


def copy_workspace(source, destination):
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns(
        '.git', '__pycache__', '*.pyc', 'round_selection.json'))


def preserve_checkpoint(workspace, capture, result):
    """Only a successful execution producing BOTH delivery artifacts gets a checkpoint."""
    if result['exit_code'] != 0 or not {'scene.blend', 'final.png'} <= set(result['saved_artifacts']):
        return None
    if not (workspace / 'build.py').is_file():
        return None
    saved = capture / 'checkpoint'
    copy_workspace(workspace, saved)
    for path in saved.rglob('*'):
        if path.is_file():
            path.chmod(path.stat().st_mode & ~0o222)
    record = {'id': capture.name, 'workspace': str(saved), 'image': str(saved / 'final.png'),
              'command': str(capture / 'command.json'), 'execution_result': str(capture / 'result.json'),
              'created_at': time.time(), 'source': 'actual_successful_blender_execution',
              'quality': 'not_evaluated'}
    write(capture / 'checkpoint.json', record)
    return record


def source_versions(directory):
    return {str(path.relative_to(directory)): path.read_bytes()
            for path in directory.rglob('*.py') if '.git' not in path.parts}


class RoundWorkflow:
    def __init__(self, workspace=Path('/app'), capture=Path('/capture'), maximum_reminders=2):
        self.workspace, self.capture = Path(workspace), Path(capture)
        self.maximum_reminders = maximum_reminders
        self.reads = []
        self.reminders = 0
        self.completed = False

    def checkpoints(self):
        rows = [json.loads(path.read_text()) for path in sorted(self.capture.glob('blender_*/checkpoint.json'))]
        return sorted(rows, key=lambda row: row['created_at'])

    def inspect(self):
        rows = self.checkpoints()
        revised = []
        for before in rows:
            observations = [row['at'] for row in self.reads if row['checkpoint_id'] == before['id']]
            if not observations:
                continue
            for after in rows:
                command = json.loads(Path(after['command']).read_text())
                if command['started_at'] <= min(observations):
                    continue
                if source_versions(Path(before['workspace'])) != source_versions(Path(after['workspace'])):
                    revised.append({'before': before['id'], 'after': after['id'],
                                    'basis': 'source_bytes_changed_after_observation; semantic_change_not_verified'})
        selected_path = self.workspace / 'round_selection.json'
        try:
            selection = json.loads(selected_path.read_text()) if selected_path.is_file() else None
        except json.JSONDecodeError:
            selection = None
        if not isinstance(selection, dict):
            selection = None
        read_ids = {row['checkpoint_id'] for row in self.reads}
        missing = []
        if not rows:
            missing.append('Produce build.py, scene.blend and final.png in a successful recorded Blender execution.')
        elif rows[0]['id'] not in read_ids:
            missing.append('Read the first preserved checkpoint image.')
        if not revised:
            missing.append('After reading a render, revise your source and execute it to save a new scene and render.')
        elif not any(row['after'] in read_ids for row in revised):
            missing.append('Read the image from a revised checkpoint.')
        if not selection or selection.get('checkpoint_id') not in read_ids or not str(selection.get('reason') or '').strip():
            missing.append('Write round_selection.json with an inspected checkpoint_id and your comparison reason.')
        return {'status': 'completed' if self.completed else 'ready' if not missing else 'incomplete',
                'checkpoints': rows, 'observations': self.reads, 'revision_links': revised,
                'selection': selection, 'missing_requirements': missing, 'reminders': self.reminders,
                'limits': 'Mechanical evidence only. Reading does not prove understanding; source changes do not prove substantive revision; best-version choice is the student judgment.'}

    def save(self):
        result = self.inspect()
        write(self.capture / 'round_workflow.json', result)
        return result

    async def on_read(self, data, tool_use_id, context):
        # PostToolUse is only emitted after the SDK Read tool returns successfully.
        path = Path(data['tool_input']['file_path'])
        if not path.is_absolute():
            path = self.workspace / path
        if not path.is_file() or path.suffix.lower() != '.png':
            return {}
        content = path.read_bytes()
        for row in self.checkpoints():
            if content == Path(row['image']).read_bytes():
                self.reads.append({'checkpoint_id': row['id'], 'path': str(path), 'at': time.time(),
                                   'tool_use_id': tool_use_id, 'sdk_hook': 'PostToolUse:Read',
                                   'response_type': type(data.get('tool_response')).__name__})
        self.save()
        return {}

    async def on_stop(self, data, tool_use_id, context):
        if self.completed:
            return {}
        result = self.save()
        if result['missing_requirements']:
            if self.reminders >= self.maximum_reminders:
                return {}  # The separate workflow status remains incomplete; never invent success.
            self.reminders += 1
            self.save()
            return {'decision': 'block', 'reason': 'Shared within-round requirements remain incomplete. '
                    'Continue in this same session within the remaining original budget: '
                    + ' '.join(result['missing_requirements'])}
        selected = next(row for row in result['checkpoints'] if row['id'] == result['selection']['checkpoint_id'])
        finalization = self.capture / 'round_finalization'
        copy_workspace(self.workspace, finalization / 'before_restore')
        write(finalization / 'selection.json', result['selection'])
        # Restore exactly the student's selected bundle, not an evaluator-selected answer.
        for path in Path(selected['workspace']).rglob('*'):
            if path.is_file():
                target = self.workspace / path.relative_to(selected['workspace'])
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
                target.chmod(target.stat().st_mode | 0o200)
        self.completed = True
        self.save()
        return {}
