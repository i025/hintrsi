"""Audit saved student conditions and feedback/action evidence; never execute a run."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from collect_results import READ_ERRORS, existing, read, round_activity, rows, session

ROOT = Path(__file__).resolve().parents[1]


def text_blocks(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [text for item in value for text in text_blocks(item)]
    if isinstance(value, dict):
        return [text for key, item in value.items() if key in ['content', 'text']
                for text in text_blocks(item)]
    return []


def trace_events(student):
    trajectory = read(student / 'capture/trajs.json', {}).get('trajectories', {}).get('main_agent')
    tools, results = {}, {}
    for index, line in enumerate((trajectory or '').splitlines()):
        event = json.loads(line)
        for block in event.get('message', {}).get('content', []):
            if event.get('type') == 'assistant' and block.get('name'):
                tools[block['id']] = {'index': index, 'name': block['name'], 'input': block.get('input', {})}
            if event.get('type') == 'user' and block.get('tool_use_id'):
                results[block['tool_use_id']] = block
    return tools, results


def ordered_revisions(student, workflow, activity, tools, results):
    """Confirm direct source edits after a read and before the associated execution."""
    pairs = []
    for pair in (activity or {}).get('adjacent_execution_pairs', []):
        execution_ids = [key for key, value in results.items()
                         if f"Preserved checkpoint: {pair['after']}" in '\n'.join(text_blocks(value.get('content')))]
        execution = tools.get(execution_ids[0]) if len(execution_ids) == 1 else None
        observations = [item['tool_use_id'] for item in workflow.get('observations', [])
                        if item.get('checkpoint_id') == pair['before'] and item.get('tool_use_id') in tools]
        reads = [key for key in observations if execution and tools[key]['index'] < execution['index']]
        edits = [key for key, value in tools.items()
                 if execution and value['name'] in ['Edit', 'Write']
                 and value['input'].get('file_path') == '/app/build.py'
                 and key in results and not results[key].get('is_error')
                 and any(tools[read_id]['index'] < value['index'] < execution['index'] for read_id in reads)]
        confirmed = False if pair['source_changed'] is False else (
            True if pair['observed_source_revision'] is True and edits else None)
        pairs.append({**pair, 'execution_tool_ids': execution_ids, 'preceding_read_tool_ids': reads,
                      'successful_direct_source_edit_ids_after_read': edits,
                      'read_then_edit_then_execution_confirmed': confirmed})
    unknown = sum(item['read_then_edit_then_execution_confirmed'] is None for item in pairs)
    count = sum(item['read_then_edit_then_execution_confirmed'] is True for item in pairs)
    return {'pairs': pairs, 'confirmed_count': count if not unknown else None,
            'known_count': count, 'unknown_pairs': unknown,
            'scope': 'Adjacent saved build.py versions plus actual Read, successful Edit/Write and linked Blender tool order. Other mutation mechanisms remain unknown; no semantic benefit is inferred.'}


def saved_evaluations(run, job):
    current = Path(job.get('evaluation_directory', run / 'evaluation'))
    paths = list(dict.fromkeys([str(current)] + job.get('prior_evaluation_directories', []) +
                              [str(path) for path in sorted(run.glob('evaluation*')) if path.is_dir()]))
    records = []
    for path in paths:
        directory = Path(path)
        if not directory.is_dir():
            continue
        feedback = read(directory / 'feedback.json', {})
        human = directory / 'human_review/review'
        records.append({'directory': str(directory), 'current_for_job': directory == current,
                        'feedback': existing(directory / 'feedback.json'),
                        'human_status': read(human / 'integration_result.json', {}).get('status'),
                        'human_summary': existing(human / 'run_summary.json'),
                        'human_runtime_status': read(human / 'runtime/status.json', {}).get('status'),
                        'rgb_status': read(directory / 'visual/session/status.json', {}).get('status'),
                        'technical_reproduction': (feedback.get('technical') or {}).get('reproduction'),
                        'assistant_review': existing(directory / 'assistant_visual_review.json')})
    return records


def audit(root):
    READ_ERRORS.clear()
    annotations = {}
    for path in sorted((root / 'analysis').glob('round*_trajectory_audit.json')):
        for entry in read(path, {}).get('runs', []):
            annotations[entry['arm'], entry['run_id']] = (path, entry)
    formal, feedback_rows = [], []
    for arm in ['terra', 'astra', 'sol']:
        study = root / arm / 'study'
        state, config = read(study / 'study.json', {}), read(study / 'configuration.json', {})
        plans = {item['id']: item for item in state.get('planned_jobs', [])}
        jobs = state.get('jobs', {})
        names = list(dict.fromkeys(list(plans) + list(jobs) +
                     [path.name for path in sorted((study / 'runs').glob('*')) if path.is_dir()]))
        for name in names:
            job = jobs.get(name, {})
            student = Path(job.get('student_run', study / 'runs' / name / 'student'))
            run = student.parent
            status, result, source = read(student / 'status.json', {}), read(student / 'result.json', {}), read(student / 'run.json', {})
            completed = status.get('status') == 'completed'
            workflow = read(student / 'capture/round_workflow.json')
            activity = round_activity(student, workflow)
            tools, results = trace_events(student) if completed else ({}, {})
            order = ordered_revisions(student, workflow, activity, tools, results) if completed else None
            comparison = read(student / 'camera_render_comparison.json')
            requests = rows(student / 'bridge/model_requests.jsonl')
            models = sorted({item['cli_requested_model'] for item in requests if item.get('cli_requested_model')})
            efforts = sorted({item['reasoning_effort'] for item in requests if item.get('reasoning_effort')})
            selected = ((workflow or {}).get('selection') or {}).get('checkpoint_id')
            selected_directory = student / 'capture' / selected / 'checkpoint' if selected else None
            files = {name: {'path': existing(student / 'workspace' / name),
                           'selected_file': existing(selected_directory / name) if selected_directory else None,
                           'matches_selected': (student / 'workspace' / name).read_bytes() == (selected_directory / name).read_bytes()
                           if completed and selected_directory and (student / 'workspace' / name).is_file()
                           and (selected_directory / name).is_file() else None}
                     for name in ['build.py', 'scene.blend', 'final.png']}
            evaluations = saved_evaluations(run, job)
            formal.append({'arm': arm, 'run_id': name, 'planned_status': plans.get(name, {}).get('status'),
                           'job_status': job.get('status'), 'student_status': status.get('status', 'not_started'),
                           'sdk_status': result.get('sdk_status', status.get('sdk_status')),
                           'stop_reason': status.get('stop_reason'), 'result_record': existing(student / 'result.json'),
                           'delivery': result.get('delivery'), 'files': files,
                           'comparison_file': existing(student / 'camera_render_comparison.json'),
                           'comparison': comparison, 'selection': (workflow or {}).get('selection'),
                           'selected_checkpoint_registered': selected in {item['id'] for item in (workflow or {}).get('checkpoints', [])} if selected else None,
                           'round_activity': activity, 'tool_ordered_revision_evidence': order,
                           'configured_model': config.get('student_model'), 'requested_model': status.get('requested_model', status.get('model')),
                           'actual_cli_requested_models': models if requests else None,
                           'actual_request_efforts': efforts if requests else None,
                           'request_model_matches_configuration': models == [config.get('student_model')] if requests else None,
                           'request_effort_is_low': efforts == ['low'] if requests else None,
                           'backend_reported_models': list(dict.fromkeys(item.get('backend_reported_model') for item in requests)) if requests else None,
                           'request_log': existing(student / 'bridge/model_requests.jsonl'),
                           'evaluations': evaluations, 'quality_success': None})
            hint = source.get('hint')
            roles = [item['role'] for item in requests[0]['request']['messages']
                     if any(hint.strip() in text for text in text_blocks(item.get('content')))] if requests and hint else []
            annotation_path, annotation = annotations.get((arm, name), (None, {}))
            semantic_complete = annotation.get('audit_status') == 'complete'
            forwarded = {}
            if completed:
                for path in sorted(student.glob('bridge/*/image_attachments.json')):
                    for attachment in read(path, []):
                        for association in attachment.get('associations', []):
                            tool_id = association.get('tool_call_id')
                            if tool_id and tool_id not in forwarded:
                                forwarded[tool_id] = {'tool_id': tool_id, 'record': str(path),
                                                      'image': attachment['path'], 'image_exists': Path(attachment['path']).is_file(),
                                                      'media_type': attachment.get('media_type')}
            feedback_rows.append({'arm': arm, 'run_id': name, 'student_status': status.get('status', 'not_started'),
                                  'learning_feedback_eligible': name.startswith(('N', 'H', 'B')),
                                  'fixed_group_report_only': name.startswith('F'),
                                  'hint_source': source.get('hint_source'), 'hint_injection': source.get('hint_injection'),
                                  'actual_initial_request_roles_containing_full_hint': roles if requests else None,
                                  'full_hint_content_confirmed': bool(roles) if hint and requests else None,
                                  'hint_match_normalization': 'Outer whitespace stripped only.',
                                  'initial_prompt': existing(student / 'inputs/prompt.txt'),
                                  'actual_checkpoint_source': source.get('checkpoint_source'),
                                  'actual_library_source': source.get('library_source'),
                                  'trajectory': existing(student / 'capture/trajs.json'),
                                  'round_activity': activity, 'tool_ordered_revision_evidence': order,
                                  'actual_forwarded_tool_images': list(forwarded.values()) if completed else None,
                                  'semantic_audit_status': annotation.get('audit_status', 'not_reviewed'),
                                  'semantic_audit': str(annotation_path) if annotation_path else None,
                                  'hint_trace': annotation.get('hint_trace') if semantic_complete else None,
                                  'revision_summary': annotation.get('revision_summary') if semantic_complete else None,
                                  'limits_from_manual_review': annotation.get('why_hint_may_not_materialize') if semantic_complete else None,
                                  'selected_delivery': files, 'evaluations': evaluations,
                                  'cost': session(student)})
    timestamp = datetime.now(timezone.utc).isoformat()
    deviations = [{'arm': row['arm'], 'run_id': row['run_id'], 'evidence': row['comparison_file'],
                   'differences': row['comparison']['differences']} for row in formal
                  if row['comparison'] and row['comparison'].get('matches') is False]
    formal_output = {'kind': 'read_only_saved_formal_view_audit', 'checked_at_utc': timestamp,
                     'generator': str(Path(__file__).resolve()), 'new_model_calls': 0, 'new_blender_executions': 0,
                     'running_directories_modified': False, 'planned_or_observed_students': len(formal),
                     'completed_students': sum(row['student_status'] == 'completed' for row in formal),
                     'observed_deviations': deviations,
                     'pending_or_unknown': [row['arm'] + '/' + row['run_id'] for row in formal if row['student_status'] != 'completed'],
                     'rows': formal, 'read_errors': list(READ_ERRORS),
                     'limits': ['SDK completion, file presence, selected-delivery consistency, independent reproduction and quality are distinct.',
                                'Formal-view records compare only saved camera/render properties; they do not prove that delivered pixels used every saved setting.',
                                'Raw pairwise revision links are not revision counts. Direct source-edit ordering adds evidence but does not prove a meaningful or beneficial change.',
                                'CLI-requested model and effort are observed; absent provider-reported identity remains null.',
                                'All plans, failures, incomplete evaluations and missing records remain visible. No historical result or render deviation is corrected.',
                                'This collection is a live snapshot; incomplete attempts are not final results. No scores or rankings are computed.']}
    feedback_output = {'kind': 'read_only_feedback_to_action_evidence_summary', 'checked_at_utc': timestamp,
                       'generator': str(Path(__file__).resolve()), 'examples': str(root / 'analysis/feedback_to_action_examples.json'),
                       'rows': feedback_rows, 'limits': ['This file is analysis-only and must not be mounted as Teacher evidence: it includes fixed-control reporting.',
                                                       'Actual Hint delivery is not demonstrated understanding, adoption, benefit or causal influence.',
                                                       'Only existing completed manual audit annotations are copied; pending semantics remain unknown.',
                                                       'Tool-image records preserve real model inputs. Independent evaluator actions are never counted as Student actions.',
                                                       'No new model calls, Blender executions, visual ratings, research hypotheses or experiment edits occur.']}
    return formal_output, feedback_output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output-directory', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output_directory or root / 'analysis'
    output.mkdir(parents=True, exist_ok=True)
    formal, feedback = audit(root)
    for name, value in [('formal_view_audit.json', formal), ('feedback_to_action_summary.json', feedback)]:
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'completed_students': formal['completed_students'],
                      'planned_or_observed_students': formal['planned_or_observed_students'],
                      'pending': formal['pending_or_unknown'], 'deviations': formal['observed_deviations'],
                      'output_directory': str(output), 'read_errors': formal['read_errors']}, indent=2))
