"""Run an isolated, single-scene human-aligned evaluation with the existing SDK."""
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'harness'))
from run_sdk_session import execute

VERSION = '0.1.0'
FIELDS = ('id', 'object_ids', 'object_description', 'relation', 'problem', 'expected_state',
          'severity', 'priority', 'importance_reason', 'confidence', 'visibility_scope',
          'evidence_ids', 'possible_causes', 'uncertainty')


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError):
        return default


def files(folder):
    return {str(p.relative_to(folder)): p.read_bytes() for p in Path(folder).rglob('*') if p.is_file()}


def tool_trace(session, output):
    trajectory = read_json(session / 'capture/trajs.json', {})
    rows = []
    for line in trajectory.get('trajectories', {}).get('main_agent', '').splitlines():
        event = json.loads(line)
        for block in event.get('message', {}).get('content', []):
            if 'name' in block and 'id' in block:
                rows.append({'event': 'tool_call', **block})
            elif 'tool_use_id' in block:
                rows.append({'event': 'tool_result', **block})
    with Path(output).open('w') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + '\n')
    return rows



def observed_diagnostic_images(session, rows):
    """Link SDK Read calls with image attachments on a subsequent model request."""
    reads = {row['id']: row.get('input', {}).get('file_path') for row in rows
             if row.get('event') == 'tool_call' and row.get('name') == 'Read'
             and str(row.get('input', {}).get('file_path', '')).startswith('/app/evidence/')}
    successful = {row.get('tool_use_id') for row in rows
                  if row.get('event') == 'tool_result' and not row.get('is_error')}
    found = []
    for path in sorted((session / 'bridge').glob('*/image_attachments.json')):
        for attachment in read_json(path, []):
            if not Path(attachment.get('path', '')).is_file():
                continue
            for association in attachment.get('associations', []):
                call = association.get('tool_call_id')
                if call in reads and call in successful:
                    found.append({'read_tool_call_id': call, 'image_path': reads[call],
                                  'request_id': path.parent.name,
                                  'attachment_index': attachment.get('attachment_index'),
                                  'media_type': attachment.get('media_type')})
    return found


def evidence_observations(output, session, rows, index, diagnostic):
    """Mark existence separately from recorded forwarding to the model."""
    requests = session / 'bridge/model_requests.jsonl'
    delivered_tools = set()
    request_map = {}
    if requests.exists():
        for line in requests.read_text().splitlines():
            record = json.loads(line)
            request = record.get('request', {})
            request_map[record.get('request_id')] = request
            delivered_tools.update(message.get('tool_call_id') for message in request.get('messages', [])
                                   if message.get('role') == 'tool' and message.get('tool_call_id'))
    success = {row.get('tool_use_id') for row in rows
               if row.get('event') == 'tool_result' and not row.get('is_error')}
    commands = [row for row in rows if row.get('event') == 'tool_call' and row.get('name') == 'Bash'
                and row.get('id') in success and row.get('id') in delivered_tools]
    attachments = []
    for manifest in (session / 'bridge').glob('*/image_attachments.json'):
        for item in read_json(manifest, []):
            path = Path(item.get('path', ''))
            if path.is_file():
                attachments.append((path, item, request_map.get(manifest.parent.name, {})))
    for entry in index:
        path = output / entry['path']
        entry['observed'] = False
        entry['observation_basis'] = 'file exists only'
        if entry['kind'] == 'initial_image':
            label = 'Reference image' if entry['id'] == 'input/reference.png' else 'Student delivered camera image'
            for attached, metadata, request in attachments:
                for association in metadata.get('associations', []):
                    location = re.fullmatch(r'messages\[(\d+)\]\.content\[(\d+)\]', association.get('location', ''))
                    if not location or association.get('role') != 'user' or association.get('tool_call_id'):
                        continue
                    message_id, content_id = map(int, location.groups())
                    messages = request.get('messages', [])
                    if message_id >= len(messages) or content_id == 0:
                        continue
                    content = messages[message_id].get('content', [])
                    if isinstance(content, list) and content_id < len(content) and content[content_id - 1].get('text') == label:
                        entry.update(observed=True, observation_basis='labelled initial image forwarded to model request')
                        break
                if entry['observed']:
                    break
        elif entry['kind'] == 'image':
            if any(x['image_path'] == '/app/' + entry['path'] and x['read_tool_call_id'] in delivered_tools for x in diagnostic):
                entry.update(observed=True, observation_basis='SDK Read image attached to subsequent model request')
        elif entry['path'].endswith('.json'):
            result = read_json(path, {})
            if isinstance(result, dict) and result.get('status') == 'ok':
                for call in commands:
                    command = call.get('input', {}).get('command', '')
                    if '/evaluator/blender_tools.py' in command and '/app/' + entry['path'] in command:
                        entry.update(observed=True, observation_basis='successful tool call and result forwarded to model', tool_call_id=call['id'])
                        break
    return index

def evidence_index(output):
    index = []
    for prefix in ('input/reference.png', 'input/student_render.png'):
        path = output / prefix
        if path.is_file():
            index.append({'id': prefix, 'path': prefix, 'kind': 'initial_image'})
    folder = output / 'evidence'
    if folder.exists():
        for path in sorted(folder.rglob('*')):
            if path.is_file() and path.name != 'view_budget.json':
                rel = str(path.relative_to(output))
                index.append({'id': rel, 'path': rel, 'kind': 'image' if path.suffix.lower() in ('.png', '.jpg', '.jpeg') else 'tool_record'})
    return index


def validate(raw, index):
    errors = []
    if not isinstance(raw, dict):
        return ['The model did not write a valid JSON object.']
    for field in ('main_defects', 'additional_observations', 'technical_findings', 'uncertainties'):
        if not isinstance(raw.get(field), list):
            errors.append(field + ' must be a list')
    if not isinstance(raw.get('coverage'), (dict, list, str)):
        errors.append('coverage is missing')
    known = {x['id'] for x in index if x.get('observed', False)}
    for i, defect in enumerate(raw.get('main_defects', []) if isinstance(raw.get('main_defects'), list) else []):
        if not isinstance(defect, dict):
            errors.append('main_defects[%d] must be an object' % i)
            continue
        for field in FIELDS:
            if field not in defect:
                errors.append('main_defects[%d] missing %s' % (i, field))
        for field in ('id', 'object_description', 'problem', 'importance_reason'):
            if not isinstance(defect.get(field), str):
                errors.append('main_defects[%d].%s must be a string' % (i, field))
        for field in ('relation', 'expected_state'):
            if defect.get(field) is not None and not isinstance(defect.get(field), str):
                errors.append('main_defects[%d].%s must be a string or null' % (i, field))
        confidence = defect.get('confidence')
        if confidence is not None and (isinstance(confidence, bool) or not isinstance(confidence, (str, int, float))):
            errors.append('main_defects[%d] confidence must be text, numeric or null' % i)
        uncertainty = defect.get('uncertainty')
        if uncertainty is not None and not isinstance(uncertainty, (str, list, dict)):
            errors.append('main_defects[%d] uncertainty must be text, an array, an object, or null' % i)
        object_ids = defect.get('object_ids')
        if isinstance(object_ids, list) and any(not isinstance(x, str) for x in object_ids):
            errors.append('main_defects[%d] object IDs must be strings' % i)
        if defect.get('severity') not in ('high', 'medium', 'low', 'unknown'):
            errors.append('main_defects[%d] has invalid severity' % i)
        if defect.get('visibility_scope') != 'main_view' and defect.get('visibility_scope') != 'inspection_view':
            errors.append('main_defects[%d] cannot be technical-only or have invalid visibility' % i)
        for field in ('object_ids', 'evidence_ids', 'possible_causes'):
            if not isinstance(defect.get(field), list):
                errors.append('main_defects[%d].%s must be a list' % (i, field))
        cited = defect.get('evidence_ids')
        if not isinstance(cited, list) or not cited or any(not isinstance(x, str) or x not in known for x in cited):
            errors.append('main_defects[%d] has missing or unknown evidence IDs' % i)
        causes = defect.get('possible_causes')
        if isinstance(causes, list):
            for cause in causes:
                if isinstance(cause, dict):
                    marked = cause.get('status') in ('hypothesis', 'verified')
                else:
                    marked = isinstance(cause, str) and any(word in cause.lower() for word in ('hypothesis', 'verified'))
                if not marked:
                    errors.append('main_defects[%d] cause must be marked hypothesis or verified' % i)
        priority = defect.get('priority')
        if priority is not None and (isinstance(priority, bool) or not isinstance(priority, (int, float))):
            errors.append('main_defects[%d] priority must be numeric or null' % i)
    return errors


def usage(session):
    def rows(path):
        if not path.exists():
            return None
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    requests = rows(session / 'bridge/model_requests.jsonl')
    tokens = rows(session / 'bridge/token_usage.jsonl')
    totals = {}
    for row in tokens or []:
        for name, value in row.get('usage', {}).items():
            if isinstance(value, (int, float)):
                totals[name] = totals.get(name, 0) + value
    reported = {x.get('request_id') for x in tokens or []}
    return {'requests': len(requests) if requests is not None else None,
            'usage_records': len(tokens) if tokens is not None else None,
            'reported_tokens': totals if tokens is not None else None,
            'requests_without_usage': [x.get('request_id') for x in requests if x.get('request_id') not in reported] if requests is not None else None,
            'billing_usd': None}


def report(output, feedback):
    lines = ['# Evaluation', '', 'Status: ' + feedback['status'], '', '## Main defects', '']
    if not feedback['main_defects']:
        lines.append('No established main defects were recorded; this does not establish a defect-free scene.')
    for row in feedback['main_defects']:
        lines += ['- **%s**: %s' % (row.get('id', '?'), row.get('problem', 'unknown')),
                  '  Evidence: ' + ', '.join(row.get('evidence_ids', [])),
                  '  Uncertainty: ' + str(row.get('uncertainty', 'unknown'))]
    lines += ['', '## Coverage', '', json.dumps(feedback['coverage'], ensure_ascii=False, indent=2),
              '', '## Uncertainties', '']
    lines += ['- ' + str(item) for item in feedback['uncertainties']]
    (output / 'report.md').write_text('\n'.join(lines) + '\n')


def evaluate(reference_image, student_blend, capability_library, output_dir, config, optional_student_render=None):
    """Evaluate one scene; all artifacts are written to a fresh explicit output directory."""
    output = Path(output_dir).resolve()
    library_root = Path(capability_library).resolve()
    if output == library_root or library_root in output.parents:
        raise ValueError('Evaluation output must be outside the capability library.')
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError('Evaluation output directory must be empty: ' + str(output))
    started = time.time()
    config = dict(config or {})
    budget = {'seconds': config.get('seconds', 900), 'calls': config.get('calls', 12),
              'max_diagnostic_views': config.get('max_diagnostic_views', 4),
              'cpus': config.get('cpus', sorted(os.sched_getaffinity(0))[:4]), 'port': config.get('port', 18865)}
    input_dir = output / 'input'
    seed = output / 'seed'
    session = output / 'session'
    input_dir.mkdir(); seed.mkdir(); (seed / 'evidence').mkdir()
    feedback = {'schema_version': '1.0', 'evaluation_id': config.get('evaluation_id', output.name),
                'status': 'failed', 'evaluator_version': VERSION, 'capability_version': None,
                'main_defects': [], 'additional_observations': [], 'technical_findings': [],
                'coverage': {'checked': [], 'not_checked': ['Evaluation did not complete.']},
                'uncertainties': [], 'evidence_index': []}
    summary = {'model': 'gpt-6.1-terra', 'reasoning_effort': 'low', 'agent_loop': 'Claude Agent SDK',
               'pipeline_enabled': False, 'budget': budget, 'status': 'failed',
               'inputs': {'reference_image': str(reference_image), 'student_blend': str(student_blend),
                          'capability_library': str(capability_library), 'student_render': str(optional_student_render) if optional_student_render else None,
                          'student_source': 'not provided', 'target_3d_gt': 'not provided', 'historical_evaluations': 'not provided'},
               'limitations': [], 'started_at': started}
    exception = None
    scene_before, library_before = None, None
    try:
        if not (1 <= budget['calls'] <= 12 and 0 <= budget['max_diagnostic_views'] <= 4 and
                len(budget['cpus']) <= 4 and len(budget['cpus']) > 0 and budget['seconds'] > 0):
            raise ValueError('Budgets require 1–12 calls, 0–4 diagnostic views, 1–4 CPUs and positive seconds.')
        reference, scene, library = Path(reference_image).resolve(), Path(student_blend).resolve(), Path(capability_library).resolve()
        for path in (reference, scene):
            if not path.is_file():
                raise FileNotFoundError(str(path))
        manifest = json.loads((library / 'manifest.json').read_text())
        for name in ('version', 'status', 'entrypoints'):
            if name not in manifest:
                raise ValueError('Capability manifest missing ' + name)
        for entry in manifest['entrypoints'].values():
            if not (library / entry).is_file():
                raise FileNotFoundError('Missing capability entrypoint: ' + str(entry))
        feedback['capability_version'] = manifest['version']
        summary['capability_manifest'] = manifest
        scene_before, library_before = scene.read_bytes(), files(library)
        shutil.copy2(reference, input_dir / 'reference.png')
        shutil.copy2(scene, input_dir / 'scene.blend')
        if optional_student_render:
            render = Path(optional_student_render).resolve()
            if not render.is_file():
                raise FileNotFoundError(str(render))
            shutil.copy2(render, input_dir / 'student_render.png')
            summary['baseline_image'] = {'source': 'supplied student render'}
        else:
            # The fixed tool renders a copy using the student's own camera and lighting.
            (output / 'baseline').mkdir()
            env = dict(os.environ, HAE_BLENDER='/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64/blender')
            cmd = [sys.executable, str(PACKAGE / 'blender_tools.py'), '--blend', str(input_dir / 'scene.blend'),
                   '--output', str(output / 'baseline/render.json'), 'render_view', '--view', 'camera',
                   '--image', str(input_dir / 'student_render.png')]
            run = subprocess.run(cmd, capture_output=True, text=True, timeout=budget['seconds'], env=env)
            (output / 'baseline/stdout.log').write_text(run.stdout)
            (output / 'baseline/stderr.log').write_text(run.stderr)
            summary['baseline_image'] = {'source': 'rendered with submitted camera', 'command': cmd, 'exit_code': run.returncode}
            if run.returncode or not (input_dir / 'student_render.png').is_file():
                raise RuntimeError('Could not produce a student baseline camera image.')
        shutil.copy2(input_dir / 'student_render.png', seed / 'student_render.png')
        write(seed / 'evidence/view_budget.json', {'used': 0, 'limit': budget['max_diagnostic_views']})
        prompt = (PACKAGE / 'prompts/evaluation.txt').read_text()
        prompt += '\nThe session budget is %s seconds, at most %s model requests, and at most %s additional diagnostic images.\n' % (budget['seconds'], budget['calls'], budget['max_diagnostic_views'])
        settings = {'role': 'teacher', 'task_kind': 'human_aligned_evaluation', 'reasoning_effort': 'low',
                    'tools': ['Bash', 'Read', 'Write'], 'hint_enabled': False,
                    'persistent_capability_enabled': False, 'online_teacher_enabled': False,
                    'readonly_mounts': [{'source': str(input_dir), 'target': '/student'},
                                        {'source': str(library), 'target': '/capability'},
                                        {'source': str(PACKAGE), 'target': '/evaluator'}],
                    'initial_images': [{'path': '/app/reference.png', 'label': 'Reference image'},
                                       {'path': '/app/student_render.png', 'label': 'Student delivered camera image'}]}
        remaining = budget['seconds'] - (time.time() - started)
        if remaining <= 0:
            raise TimeoutError('Evaluation budget exhausted before the SDK session could start.')
        summary['sdk_seconds_limit_after_setup'] = remaining
        execute(directory=str(session), image=str(input_dir / 'reference.png'), prompt=prompt,
                seconds=remaining, calls=budget['calls'], cpus=budget['cpus'], port=budget['port'],
                checkpoint=str(seed), session=settings)
    except Exception as error:
        exception = {'type': type(error).__name__, 'message': str(error)}
        (output / 'error.txt').write_text(traceback.format_exc())
    finally:
        source_evidence = session / 'workspace/evidence'
        if source_evidence.is_dir():
            shutil.copytree(source_evidence, output / 'evidence', dirs_exist_ok=True)
        else:
            (output / 'evidence').mkdir(exist_ok=True)
        rows = tool_trace(session, output / 'tool_trace.jsonl')
        index = evidence_index(output)
        observed_images = observed_diagnostic_images(session, rows)
        index = evidence_observations(output, session, rows, index, observed_images)
        raw_path = session / 'workspace/feedback.raw.json'
        raw = read_json(raw_path)
        validation = validate(raw, index)
        state = read_json(session / 'status.json', {})
        usage_record = usage(session)
        if isinstance(raw, dict):
            for key in ('additional_observations', 'technical_findings', 'uncertainties'):
                if isinstance(raw.get(key), list):
                    feedback[key] = raw[key]
            if isinstance(raw.get('coverage'), (dict, list, str)):
                feedback['coverage'] = raw['coverage']
            # Preserve the model's unmodified output separately, but never publish
            # a primary defect whose schema or evidence references are invalid.
            for defect in raw.get('main_defects', []) if isinstance(raw.get('main_defects'), list) else []:
                probe = dict(raw, main_defects=[defect])
                if not validate(probe, index):
                    feedback['main_defects'].append(defect)
        feedback['evidence_index'] = index
        if exception:
            feedback['uncertainties'].append('Evaluation failed: ' + exception['message'])
        if validation:
            feedback['uncertainties'].append('Invalid or absent model feedback: ' + '; '.join(validation))
        operation_records = [read_json(output / entry['path'], {}) for entry in index
                             if entry['path'].endswith('.json') and entry['path'].startswith('evidence/')]
        inspected = any(read_json(output / entry['path'], {}).get('operation') == 'inspect_scene' and entry['observed']
                        for entry in index if entry['path'].startswith('evidence/') and entry['path'].endswith('.json')
                        and isinstance(read_json(output / entry['path'], {}), dict))
        tool_errors = [record for record in operation_records if isinstance(record, dict) and record.get('status') == 'error']
        if not inspected:
            feedback['uncertainties'].append('Scene inspection did not complete; an empty defect list is not a clean result.')
        if tool_errors:
            feedback['uncertainties'].append('One or more inspection tools returned errors; see evidence records.')
        exceeded_time = time.time() - started > budget['seconds']
        if exceeded_time:
            feedback['uncertainties'].append('Total evaluation time exceeded the specified budget; supervisor startup and shutdown are included.')
        if state.get('status') == 'completed' and not validation and not exception and inspected and not tool_errors and not exceeded_time:
            feedback['status'] = 'complete'
        elif raw is not None:
            feedback['status'] = 'partial'
        summary.update(status=feedback['status'], model_usage=usage_record, supervisor=state,
                       tool_event_count=len(rows), scene_inspection_completed=inspected,
                       total_wall_budget_exceeded=exceeded_time,
                       diagnostic_images_forwarded=observed_images, inspection_errors=tool_errors,
                       validation_errors=validation, exception=exception,
                       seconds=time.time() - started,
                       scene_input_unchanged=(Path(student_blend).read_bytes() == scene_before) if scene_before is not None else None,
                       capability_input_unchanged=(files(capability_library) == library_before) if library_before is not None else None,
                       evidence_index='feedback.json#evidence_index')
        summary['limitations'] += ['Reference-view and diagnostic-view judgments are model observations, not human ratings.',
            'The target 3D scene, hidden geometry and exact dimensions are unknown.',
            'Relative external assets may be unavailable after the student scene is copied; inspect tool warnings.',
            'Model token totals cover only returned usage; billing is unavailable.']
        write(output / 'feedback.json', feedback)
        write(output / 'run_summary.json', summary)
        report(output, feedback)
    return feedback
