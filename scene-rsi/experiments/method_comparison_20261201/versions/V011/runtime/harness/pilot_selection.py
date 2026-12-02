"""Anonymous pairwise judgment and bounded selection from single-image reviews."""
import json
from pathlib import Path
import shutil

from PIL import Image, ImageChops, ImageStat

from run_capability_acquisition import write
import run_research_agent as research
from rsi_evidence import frozen_view_compliance


OBSERVATIONS = ('main_defects', 'additional_observations', 'technical_findings')


def _review(side):
    value = ((side or {}).get('evaluation_feedback') or {}).get('human_review') or {}
    result = value.get('result') or {}
    if value.get('status') != 'complete' or result.get('status') != 'complete':
        return None
    return {key: result.get(key, [] if key in OBSERVATIONS else None)
            for key in OBSERVATIONS + ('coverage', 'uncertainties')}


def _technical(side):
    feedback = (side or {}).get('evaluation_feedback') or {}
    delivery = (feedback.get('student') or {}).get('delivery') or {}
    technical = feedback.get('technical') or {}
    reproduction = technical.get('reproduction') or {}
    scene = technical.get('scene') or {}
    images = technical.get('images') or {}
    if delivery.get('required_files_present') is False:
        return False
    if reproduction.get('status') == 'failed' or scene.get('status') == 'failed':
        return False
    portable = (reproduction.get('result') or {}).get('source_portable_deliverables')
    if portable is False:
        return False
    if (delivery.get('required_files_present') is not True or reproduction.get('status') != 'completed'
            or portable is not True or scene.get('status') != 'completed' or images.get('status') != 'completed'):
        return None
    execution = (scene.get('result') or {}).get('execution') or {}
    if execution.get('exit_code') != 0 or execution.get('timeout') is not False:
        return False if execution.get('exit_code') not in (None, 0) or execution.get('timeout') is True else None
    return True


def prepare_pair(directory, pair, index, budget, model, reasoning_effort):
    """Give the judge only three anonymous actual images and single-scene observations."""
    directory = Path(directory)
    names = ('parent', 'candidate') if index % 2 == 0 else ('candidate', 'parent')
    sides = [pair.get(name) or {} for name in names]
    reviews = [_review(side) for side in sides]
    if any(item is None for item in reviews) or any(_technical(side) is not True for side in sides):
        return None
    reference = Path(pair['task']['reference_snapshot'])
    renders = [Path(side['attempt']['student_run']) / 'workspace/final.png' for side in sides]
    if not all(path.is_file() for path in [reference] + renders):
        return None
    anonymous = directory.parent / (directory.name + '-anonymous')
    anonymous.mkdir(parents=True)
    for source, name in zip([reference] + renders, ['reference.png', 'A.png', 'B.png']):
        shutil.copyfile(source, anonymous / name)
    write(anonymous / 'host_mapping.json', {'A': names[0], 'B': names[1], 'pair_id': pair['pair_id']})
    images = ['/evidence/001/reference.png', '/evidence/002/A.png', '/evidence/003/B.png']
    research.prepare(directory, {'role': 'selection', 'library': None,
        'inputs': {'A': reviews[0], 'B': reviews[1], 'images': images},
        'evidence': [str(anonymous / name) for name in ['reference.png', 'A.png', 'B.png']],
        'development_gt': [], 'gt_authorized': False, 'model': model,
        'reasoning_effort': reasoning_effort, 'budget': budget})
    # Keep host provenance outside the mounted index so A/B identity stays anonymous.
    index_path = directory / 'inputs/evidence_index.json'
    evidence_index = json.loads(index_path.read_text())
    for row in evidence_index.get('files', []):
        row['source'] = row['path']
    for rows in evidence_index.get('selections', {}).values():
        for row in rows:
            row['source'] = row['path']
    write(index_path, evidence_index)
    invocation_path = directory / 'inputs/invocation.json'
    invocation = json.loads(invocation_path.read_text())
    invocation['session']['initial_images'] = [{'path': image, 'label': label}
        for image, label in zip(images, ['Reference', 'A', 'B'])]
    write(invocation_path, invocation)
    write(directory / 'session/inputs/images.json', invocation['session']['initial_images'])
    return {'directory': str(directory), 'mapping': names, 'reviews': reviews}


def pair_judgment(pair, prepared, output, session_completed):
    unknown = {'pair_id': pair['pair_id'], 'classification': 'unknown', 'overall_non_regression': None,
               'source': 'independent_selection_model', 'record': str(Path(prepared['directory']) / 'research.json') if prepared else None}
    if not prepared or not session_completed or not isinstance(output, dict):
        return unknown
    refs = output.get('evidence_refs') or []
    valid = {'A:IMAGE', 'B:IMAGE'}
    for label, review in zip(('A', 'B'), prepared['reviews']):
        for kind in OBSERVATIONS:
            valid.update(f"{label}:{kind}:{row['id']}" for row in review.get(kind, []) if row.get('id'))
    direction = output.get('direction')
    if (direction not in ('A_better', 'B_better', 'equal', 'unknown') or not output.get('target')
            or not output.get('rationale') or not output.get('limitations') or not isinstance(refs, list)
            or not all(isinstance(item, str) for item in refs)
            or not set(refs) <= valid or not {'A:IMAGE', 'B:IMAGE'} <= set(refs)):
        return unknown
    if direction == 'unknown':
        return unknown
    better = direction[0] if direction.endswith('_better') else None
    classification = ('equal' if better is None else
                      'improved' if prepared['mapping'][0 if better == 'A' else 1] == 'candidate' else 'regressed')
    non_regression = output.get('overall_non_regression_for_better') if classification == 'improved' else None
    if non_regression is not None and type(non_regression) is not bool:
        return unknown
    return {**unknown, 'classification': classification, 'overall_non_regression': non_regression,
            'target': output['target'], 'rationale': output['rationale'], 'limitations': output['limitations'],
            'evidence_refs': refs}


def images_attached(directory):
    """Match labelled images to a successful CLI request and the staged pixels."""
    directory = Path(directory)
    bridge = directory / 'session/bridge'
    response_log = bridge / 'model_responses.jsonl'
    if not response_log.is_file():
        return False
    try:
        responses = [json.loads(line) for line in response_log.read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        return False
    successful = {row['request_id'] for row in responses if row.get('response') and row.get('request_id')}
    expected = directory.parent / (directory.name + '-anonymous')
    for request_id in successful:
        request = bridge / request_id
        try:
            attachments = json.loads((request / 'image_attachments.json').read_text())
            payload = json.loads((request / 'model_input.json').read_text())
            files = {item['attachment_index']: item for item in attachments}
            matched = set()
            for message_index, message in enumerate(payload['messages']):
                content = message.get('content')
                if message.get('role') != 'user' or not isinstance(content, list):
                    continue
                for index, item in enumerate(content):
                    if not isinstance(item, dict) or item.get('type') != 'sdk_image_attachment' or index == 0:
                        continue
                    previous = content[index - 1]
                    label = previous.get('text') if isinstance(previous, dict) and previous.get('type') == 'text' else None
                    filename = {'Reference': 'reference.png', 'A': 'A.png', 'B': 'B.png'}.get(label)
                    if not filename:
                        continue
                    attachment = files[item['attachment_index']]
                    location = f'messages[{message_index}].content[{index}]'
                    if not any(row.get('role') == 'user' and row.get('location') == location
                               for row in attachment.get('associations', [])):
                        continue
                    actual = Path(attachment['path'])
                    if actual.parent != request:
                        continue
                    with Image.open(expected / filename) as source, Image.open(actual) as received:
                        source, received = source.convert('RGB'), received.convert('RGB')
                        if source.size != received.size:
                            continue
                        difference = ImageChops.difference(source, received)
                        if attachment['media_type'] == 'image/jpeg':
                            # SDK image conversion may use lossy JPEG. Compare the actual
                            # image dimensions and RGB pixels, not a checksum or filename.
                            same = max(ImageStat.Stat(difference).mean) <= 3.0
                        else:
                            same = difference.getbbox() is None
                        if same:
                            matched.add(label)
            if matched == {'Reference', 'A', 'B'}:
                return True
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            continue
    return False


def select(comparison, functional, judgments, required_task_count=2):
    """Apply the predeclared task-count gate; no score or defect-count arithmetic."""
    pairs = comparison.get('pairs') or []
    by_id = {row['pair_id']: row for row in judgments}
    rows = []
    for pair in pairs:
        result = by_id.get(pair['pair_id']) or {'classification': 'unknown', 'overall_non_regression': None}
        row = {'pair_id': pair['pair_id'], 'task_id': pair['task']['task_id'],
               'parent_technical': _technical(pair.get('parent')),
               'candidate_technical': _technical(pair.get('candidate')), **result}
        view = frozen_view_compliance(pair)
        if view['status'] != 'not_required':
            row['frozen_view_compliance'] = view
        rows.append(row)
    if (functional or {}).get('verified_checks_passed') is not True:
        decision = 'insufficient'
    elif len({row['task_id'] for row in rows}) != required_task_count:
        decision = 'insufficient'
    elif any(row.get('frozen_view_compliance', {}).get('status') in ['changed', 'unknown'] for row in rows):
        decision = 'insufficient'
    elif any(row['candidate_technical'] is False or row['classification'] == 'regressed'
             or row.get('overall_non_regression') is False for row in rows):
        decision = 'reject'
    elif any(row['parent_technical'] is not True or row['candidate_technical'] is not True
             or row['classification'] == 'unknown'
             or (row['classification'] == 'improved' and row.get('overall_non_regression') is not True) for row in rows):
        decision = 'insufficient'
    elif any(row['classification'] == 'improved' for row in rows):
        decision = 'accept'
    else:
        decision = 'keep_parent'
    return {'decision': decision, 'pairs': rows, 'source': 'independent_selection_model',
            'note': 'Pairwise decisions are separate model judgments, not J0/J* pairwise preferences or human ratings. Unknown evidence never promotes.'}
