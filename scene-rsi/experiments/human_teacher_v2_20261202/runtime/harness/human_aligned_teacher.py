"""Initial guidance and review using frozen human knowledge and existing inspections."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys

from isolation import ROOT
from run_capability_acquisition import write

KNOWLEDGE_FILES = ['evaluation_knowledge.md', 'importance_knowledge.md']


def load(path, default=None):
    path = Path(path)
    return json.loads(path.read_text()) if path.is_file() else default


def lines(path):
    path = Path(path)
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def prepare_teacher(directory, configuration, session, prompt):
    directory = Path(directory)
    options = configuration['human_aligned_teacher']
    phase, stage = options['phase'], options['stage_id']
    if phase not in ('initial', 'review'):
        raise ValueError('Human-aligned teacher phase must be initial or review.')
    if not stage or Path(stage).name != stage or stage in ('.', '..'):
        raise ValueError('Use one stable path component for the teacher stage ID.')
    if configuration.get('model') != 'gpt-6-astra' or configuration.get('reasoning_effort') != 'medium':
        raise ValueError('The combined teacher uses the approved gpt-6-astra / medium configuration.')
    if phase == 'initial' and options.get('student_run'):
        raise ValueError('Initial guidance does not receive a student result.')
    library = Path(options['knowledge_library']).resolve()
    knowledge = directory / 'knowledge'
    knowledge.mkdir()
    for name in KNOWLEDGE_FILES:
        shutil.copy2(library / name, knowledge / name)
    manifest = load(library / 'manifest.json', {})
    write(knowledge / 'source.json', {'version': manifest.get('capability_version'),
        'status': manifest.get('status', 'provisional'), 'entries': KNOWLEDGE_FILES})
    session['readonly_mounts'].append({'source': str(knowledge), 'target': '/knowledge/' + stage})
    session['teacher_stage_id'] = stage
    session['human_aligned_teacher_phase'] = phase
    root = '/teacher/' + stage + '/workspace'
    initial = []
    def image(source, identifier, label):
        source = Path(source).resolve()
        target = directory / 'seed/evidence' / identifier / source.name
        target.parent.mkdir(parents=True)
        shutil.copy2(source, target)
        relative = str(target.relative_to(directory / 'seed'))
        session['initial_images'].append({'path': root + '/' + relative, 'label': label.replace('(' + identifier + ')', '(' + stage + ':' + identifier + ')')})
        initial.append({'id': identifier, 'qualified_id': stage + ':' + identifier,
            'kind': 'reference_image' if identifier == 'REF' else 'current_student_baseline',
            'files': [relative], 'diagnostic_image': False, 'source': str(source)})
    image(options['reference_image'], 'REF', 'Reference image (REF)')
    student, missing = None, []
    if phase == 'review':
        student = Path(options['student_run']).resolve()
        workspace = student / 'workspace'
        if not workspace.is_dir():
            raise FileNotFoundError('Student run must contain its actual workspace: ' + str(student))
        if (workspace / 'final.png').is_file():
            image(workspace / 'final.png', 'BASE', 'Current Student normal-view baseline (BASE)')
        else:
            missing.append('Student final.png was not delivered; no substitute image is generated.')
        if (workspace / 'scene.blend').is_file():
            snapshot = directory / 'student'
            snapshot.mkdir()
            shutil.copy2(workspace / 'scene.blend', snapshot / 'student.blend')
            resources = []
            for resource in options.get('student_resources', []):
                source = Path(resource['source']).resolve()
                relative = Path(resource['relative_path'])
                if relative.is_absolute() or '..' in relative.parts or relative == Path('student.blend'):
                    raise ValueError('Student resource path must be relative and cannot replace student.blend.')
                target = snapshot / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                resources.append({'source': str(source), 'path': str(relative)})
            session['readonly_mounts'].append({'source': str(snapshot), 'target': '/student/' + stage})
            session['inspection_tools'] = {'source': str(ROOT / 'human_aligned_evaluator/evaluator'),
                'context': {'workspace': root, 'student_blend': '/student/' + stage + '/student.blend',
                    'max_extra_views': 2, 'render_max_dimension': 640, 'tool_timeout_seconds': 120}}
        else:
            resources = []
            missing.append('Student scene.blend was not delivered; scene inspection tools are unavailable.')
    else:
        resources = []
    metadata = {'phase': phase, 'stage_id': stage, 'scope': options['scope'],
        'reference_source': str(Path(options['reference_image']).resolve()),
        'student_run': str(student) if student else None,
        'knowledge_source': str(library), 'knowledge_entries': KNOWLEDGE_FILES,
        'knowledge_status': manifest.get('status', 'provisional'),
        'inspection_enabled': bool(session.get('inspection_tools')),
        'inspection_context': session.get('inspection_tools', {}).get('context'),
        'initial_images': initial, 'student_resources': resources, 'missing': missing,
        'evaluation_role': 'development_teacher_feedback_not_independent_evaluation',
        'human_alignment_validation': 'provisional', 'student_input_scope': 'compressed_hint_only'}
    write(directory / 'teacher.json', metadata)
    write(directory / 'inputs/human_teacher.json', metadata)
    prompt = (ROOT.parent / 'prompts' / ('human_teacher_' + phase + '.txt')).read_text()
    prompt += '\nCurrent stage: ' + stage + '. Stable output and evidence directory: ' + root + '.\n'
    prompt += ('Tool-local IDs such as E0001 refer to this stage only. Cite ' + stage +
               ':E0001 (and ' + stage + ':REF / ' + stage + ':BASE) in persistent feedback. '
               'Older evidence must name its original stage; never reinterpret old IDs as current results.\n')
    prompt += 'Current factual input manifest: /research/human_teacher.json. Source access mappings: /research/evidence_index.json.\n'
    if missing:
        prompt += 'Missing inputs: ' + ' '.join(missing) + '\n'
    prompt += 'Frozen human-alignment knowledge is provisional; it is not a new human rating.\n'
    for name in KNOWLEDGE_FILES:
        prompt += '\nFrozen knowledge /knowledge/' + stage + '/' + name + ':\n' + (knowledge / name).read_text() + '\n'
    prompt += ('\nExecution budget: ' + str(configuration['budget']['seconds']) + ' seconds, at most ' +
               str(configuration['budget']['calls']) + ' model requests; at most two diagnostic renders through inspection tools. '
               'Do not bypass the inspection-render limit using arbitrary Blender commands. '
               'Do not add or run hash/checksum verification.\n')
    return prompt


def collect_teacher(directory, output_path=None):
    directory = Path(directory)
    metadata = load(directory / 'teacher.json')
    if metadata is None:
        return None
    stage = metadata['stage_id']
    session, workspace = directory / 'session', directory / 'session/workspace'
    trusted = session / 'capture/trusted_tool_trace.jsonl'
    records = lines(trusted) if trusted.is_file() else []
    evidence = list(metadata['initial_images'])
    for record in records:
        evidence.append({'id': record['id'], 'qualified_id': record['id'] if record['id'].startswith(stage + ':') else stage + ':' + record['id'],
            'kind': record['operation'], 'files': record['files'], 'diagnostic_image': record['diagnostic_image'],
            'status': record['status'], 'result': record['result'],
            'image_generated': bool(record.get('image_path')) or any(name.endswith('/render.png') for name in record['files'])})
    sys.path.insert(0, str(ROOT / 'human_aligned_evaluator'))
    from evaluator.schema import delivery_evidence
    trajectory = load(session / 'capture/trajs.json', {})
    stage_tool_calls = set()
    for line in trajectory.get('trajectories', {}).get('main_agent', '').splitlines():
        message = json.loads(line)
        for block in message.get('message', {}).get('content', []):
            if isinstance(block, dict) and block.get('name', '').startswith('mcp__checks__') and block.get('id'):
                stage_tool_calls.add(block['id'])
    requests = deepcopy(lines(session / 'bridge/model_requests.jsonl'))
    # The frozen delivery helper recognizes REF/BASE labels. Normalize only this
    # stage's labels: a preceding round's images cannot establish new delivery.
    labels = {'Reference image (' + stage + ':REF)': 'Reference image (REF)',
              'Current Student normal-view baseline (' + stage + ':BASE)': 'Current Student normal-view baseline (BASE)'}
    for request in requests:
        messages = request.get('request', {}).get('messages', [])
        request.setdefault('request', {})['messages'] = [message for message in messages
            if message.get('role') != 'tool' or message.get('tool_call_id') in stage_tool_calls]
        for message in request['request']['messages']:
            content = message.get('content', [])
            if not isinstance(content, list):
                continue
            for part in content:
                if isinstance(part, dict) and part.get('type') == 'text':
                    text = part.get('text', '')
                    if text in labels:
                        part['text'] = labels[text]
                    elif text in labels.values():
                        part['text'] = 'Historical image without this stage identifier'
    # The frozen checker validates image bytes only for diagnostic views. An
    # original-view render is still a real tool image: use that same check on
    # a receipt copy, without relabeling the actual view in the saved evidence.
    receipts = deepcopy(evidence)
    for item in receipts:
        if item.get('image_generated'):
            item['diagnostic_image'] = True
    delivery_evidence(requests, lines(session / 'bridge/model_responses.jsonl'), receipts, workspace)
    for item, receipt in zip(evidence, receipts):
        for key in ['delivered', 'image_delivered']:
            if key in receipt:
                item[key] = receipt[key]
    for item in evidence:
        item['visible_paths'] = ['/teacher/' + stage + '/workspace/' + name for name in item.get('files', [])]
    outputs = {}
    for name in ['diagnosis.json', 'result.json']:
        try:
            outputs[name] = {'status': 'available', 'value': load(workspace / name)} if (workspace / name).is_file() else {'status': 'missing', 'value': None}
        except json.JSONDecodeError as error:
            outputs[name] = {'status': 'invalid', 'value': None, 'error': str(error)}
    record = {'stage_id': stage, 'phase': metadata['phase'], 'scope': metadata['scope'],
        'sdk_status': load(session / 'status.json'), 'trusted_tool_trace_available': trusted.is_file(),
        'tool_records': records, 'current_stage_tool_use_ids': sorted(stage_tool_calls),
        'evidence': evidence, 'outputs': outputs,
        'hint_full_available': (workspace / 'hint_full.md').is_file(),
        'missing_inputs': metadata['missing'], 'diagnostic_coverage': 'recorded' if any(
            row.get('diagnostic_image') and row.get('image_delivered') for row in evidence) else 'unknown',
        'inspection_render_coverage': 'recorded' if any(
            row.get('image_generated') and row.get('image_delivered') for row in evidence) else 'unknown',
        'claims_are_not_independently_validated': True, 'human_alignment_validation': 'provisional',
        'scope_note': 'This records development teacher observations, not a frozen independent evaluation or human preference label.'}
    write(output_path or directory / 'human_teacher_evidence.json', record)
    return record
