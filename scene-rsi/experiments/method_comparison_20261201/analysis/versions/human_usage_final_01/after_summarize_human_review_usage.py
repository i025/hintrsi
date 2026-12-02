"""Read existing evaluator evidence; never run a model, Blender, or an evaluation."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def inspect_review(review, prior):
    summary = read(review / 'run_summary.json', {})
    feedback = read(review / 'feedback.json', {})
    trace = lines(review / 'tool_trace.jsonl')
    index = read(review / 'evidence_index.json', [])
    calls, returns, returned_evidence = {}, {}, {}
    raw = read(review / 'runtime/capture/trajs.json', {})
    for line in raw.get('trajectories', {}).get('main_agent', '').splitlines():
        event = json.loads(line)
        for block in event.get('message', {}).get('content', []):
            if not isinstance(block, dict):
                continue
            if block.get('name') and block.get('id'):
                calls[block['id']] = block
            if block.get('tool_use_id'):
                returns[block['tool_use_id']] = block
                content = block.get('content', [])
                for item in content if isinstance(content, list) else []:
                    if item.get('type') == 'text' and item.get('text', '').startswith('{'):
                        payload = json.loads(item['text'])
                        if payload.get('evidence_id'):
                            returned_evidence[payload['evidence_id']] = block['tool_use_id']

    source_images = []
    for evidence in index:
        for filename in evidence.get('files', []):
            path = review / filename
            if path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp') and path.exists():
                source_images.append((evidence['id'], path, path.read_bytes()))
    response_ids = {row.get('request_id') for row in lines(review / 'runtime/bridge/model_responses.jsonl')}
    request_records, deliveries = [], []
    for request in lines(review / 'runtime/bridge/model_requests.jsonl'):
        rid = request['request_id']
        directory = review / 'runtime/bridge' / rid
        command = read(directory / 'command.json', [])
        image_args = [command[i + 1] for i, value in enumerate(command[:-1]) if value == '--image']
        request_records.append({
            'request_id': rid, 'timestamp': request.get('timestamp'),
            'requested_model': request.get('requested_model'), 'recorded_actual_model': request.get('actual_model'),
            'cli_model': command[command.index('--model') + 1] if '--model' in command else None,
            'reasoning_effort': request.get('reasoning_effort'), 'image_arguments': len(image_args),
            'response_recorded': rid in response_ids, 'command_file': str(directory / 'command.json'),
            'attachment_index': str(directory / 'image_attachments.json')})
        for image in read(directory / 'image_attachments.json', []):
            path = Path(image['path'])
            data = path.read_bytes() if path.exists() else None
            for eid, source, original in source_images:
                if data != original:
                    continue
                call_id = returned_evidence.get(eid)
                tool = next((row for row in trace if row['id'] == eid), None)
                deliveries.append({
                    'evidence_id': eid, 'source_image': str(source), 'request_id': rid,
                    'request_timestamp': request.get('timestamp'), 'attachment_path': str(path),
                    'media_type': image.get('media_type'), 'byte_for_byte_equal_to_evidence_image': True,
                    'passed_to_cli_image_argument': str(path) in image_args,
                    'associations': image.get('associations', []), 'sdk_tool_call_id': call_id,
                    'association_matches_sdk_tool_result': any(x.get('tool_call_id') == call_id
                        for x in image.get('associations', [])) if call_id else None,
                    'after_tool_completed': request.get('timestamp', 0) >= tool['started_at'] + tool['seconds'] if tool else None,
                    'model_response_recorded': rid in response_ids})

    tools = []
    for item in trace:
        eid = item['id']
        call_id = returned_evidence.get(eid)
        call = calls.get(call_id, {})
        stdout = review / 'evidence' / eid / 'stdout.log'
        tools.append({
            'evidence_id': eid, 'operation': item['operation'], 'arguments': item.get('arguments'),
            'status': item.get('status'), 'argv': item.get('argv'), 'exit_code': item.get('exit_code'),
            'seconds': item.get('seconds'), 'sdk_tool_call_id': call_id, 'sdk_tool_name': call.get('name'),
            'sdk_arguments_match_tool_record': call.get('input') == item.get('arguments'),
            'sdk_tool_result_recorded': call_id in returns, 'sdk_tool_is_error': returns.get(call_id, {}).get('is_error'),
            'files': [{'path': str(review / name), 'exists': (review / name).exists()} for name in item.get('files', [])],
            'stdout_contains_blender_version': 'Blender ' in stdout.read_text(errors='replace') if stdout.exists() else False,
            'result_blender_version': item.get('result', {}).get('blender_version'),
            'result_limitations': item.get('result', {}).get('limitations', []),
            'diagnostic_image': item.get('diagnostic_image'),
            'render_details': {key: value for key, value in item.get('result', {}).items() if key in (
                'camera', 'diagnostic', 'original_settings', 'diagnostic_settings', 'view', 'isolate', 'hidden_object_ids', 'limitations')}})

    evaluation = review.parents[1]
    joint = read(evaluation / 'feedback.json', {})
    assistant = read(evaluation / 'assistant_visual_review.json')
    rgb = read(evaluation / 'visual/session/inputs/session.json', {})
    row = {key: summary.get(key) for key in ('model', 'reasoning_effort', 'capability_version',
        'human_alignment_validation', 'budget', 'input_scope', 'forbidden_inputs_mounted',
        'student_source_provided', 'input_preservation')}
    row.update({key: feedback.get(key) for key in ('main_defects', 'additional_observations',
        'technical_findings', 'coverage', 'uncertainties')})
    row.update({
        'review_directory': str(review), 'status': 'complete',
        'feedback_file': str(review / 'feedback.json'), 'summary_file': str(review / 'run_summary.json'),
        'tool_trace_file': str(review / 'tool_trace.jsonl'), 'evidence_index_file': str(review / 'evidence_index.json'),
        'summary_zh': prior.get('summary_zh', '实际检查、图像传递及覆盖限制见本条记录，判断来自评价模型。'),
        'judgment_type': 'human_aligned_model_judgment_not_human_rating',
        'actual_blender_tools': tools, 'image_deliveries': deliveries, 'model_requests': request_records,
        'cost': {key: summary.get(key) for key in ('model_requests', 'model_responses', 'known_token_usage',
            'usage_missing_requests', 'usage_is_lower_bound', 'currency_cost', 'elapsed_seconds')},
        'supervisor_blender_execution_counter': summary.get('supervisor_state', {}).get('blender_executions'),
        'supervisor_counter_caveat': 'MCP inspection worker calls are recorded separately in tool_trace; the generic Student Blender wrapper counter can remain zero.',
        'rgb_evaluation': {'kind': 'independent_rgb_model_judgment',
            'feedback_location': str(evaluation / 'feedback.json') + '#/visual',
            'recorded_status': joint.get('visual', {}).get('status'),
            'session_config': str(evaluation / 'visual/session/inputs/session.json'),
            'tools': rgb.get('tools'), 'initial_images': rgb.get('initial_images'),
            'note': 'Separate reference/render-only model evaluation; its scores are not human preference labels and do not rank runs in this audit.'},
        'assistant_visual_review': {'path': str(evaluation / 'assistant_visual_review.json'),
            'available': assistant is not None,
            **{key: assistant.get(key) if assistant else None for key in ('source_kind', 'human_rating',
                'new_human_annotation', 'rgb_scores_used', 'gt_used_by_this_review', 'observations')},
            'note': 'Main assistant observations, separate from evaluator feedback and actual human labels.'},
        'integrated_feedback': {'file': str(evaluation / 'feedback.json'),
            'human_review_field_present': isinstance(joint.get('human_review'), dict),
            'human_review_record': joint.get('human_review')},
        'diagnostic_delivery_checks': [{'evidence_id': tool['evidence_id'],
            'verified_later_model_input': any(delivery['evidence_id'] == tool['evidence_id']
                and delivery['passed_to_cli_image_argument'] and delivery['after_tool_completed']
                and delivery['association_matches_sdk_tool_result'] and delivery['model_response_recorded']
                for delivery in deliveries)} for tool in tools if tool['diagnostic_image']]})
    return row


def summarize(root, output):
    previous = read(output, {})
    prior = {row['review_directory']: row for row in previous.get('per_run', [])}
    complete, pending = [], []
    for run in sorted(root.glob('*/study/runs/*')):
        if not run.is_dir():
            continue
        job = read(run.parents[1] / 'study.json', {}).get('jobs', {}).get(run.name, {})
        current_student = Path(job.get('student_run', run / 'student'))
        identity = {'model_arm': run.parents[2].name, 'run_id': run.name,
                    'current_student': str(current_student),
                    'student_status': read(current_student / 'status.json', {}).get('status'),
                    'student_status_record': str(current_student / 'status.json'),
                    'student_attempts': [{'directory': str(path),
                        'current_for_job': path == current_student,
                        'status': read(path / 'status.json', {}).get('status'),
                        'status_record': str(path / 'status.json')}
                        for path in sorted(run.glob('student*')) if path.is_dir()]}
        reviews = sorted(run.glob('evaluation*/human_review/review'))
        if not reviews:
            pending.append({**identity, 'status': 'pending', 'run_directory': str(run),
                'reason': 'No human-aligned review directory exists at this snapshot.'})
        for review in reviews:
            summary = read(review / 'run_summary.json', {})
            evaluation = read(review.parents[1] / 'evaluation.json', {})
            review_identity = {**identity, 'reviewed_student': evaluation.get('student_run')}
            if not (review / 'feedback.json').exists() or summary.get('status') != 'complete':
                pending.append({**review_identity, 'status': summary.get('status') or 'pending', 'review_status': summary.get('status'),
                    'review_directory': str(review), 'recorded_tools_so_far': len(lines(review / 'tool_trace.jsonl'))})
                continue
            row = inspect_review(review, prior.get(str(review), {}))
            row.update(review_identity)
            row['evaluation_directories_without_human_review'] = [str(path) for path in run.glob('evaluation*')
                if path.is_dir() and not (path / 'human_review/review').exists()]
            row['engineering_continuations'] = [str(path) for path in root.glob('versions/*/change.json')
                if read(path, {}).get('affected_run') == identity['model_arm'] + '/' + identity['run_id']]
            complete.append(row)
    operations = Counter(tool['operation'] for row in complete for tool in row['actual_blender_tools'])
    report = {'summary_zh': previous.get('summary_zh') or '记录真实 Blender 检查与后续模型图像输入；反馈为模型判断，不是真人评分。',
        'shared_limits_zh': previous.get('shared_limits_zh') or [
            '人类对齐效果仍为 provisional；不能将自动评价当作真人偏好验证。',
            '检查覆盖与未检查内容逐运行保留，不由工具次数推断质量或穿模检查完成。',
            '本报告不按分数排名，也不会注入任何研究或学生会话。'],
        'kind': 'read_only_human_aligned_evaluator_actual_usage_audit',
        'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'source_root': str(root),
        'analysis_script': str(Path(__file__).resolve()),
        'audit_started_models': False, 'audit_started_blender': False, 'existing_outputs_modified': False,
        'injected_into_teacher': False, 'human_scores_created': False, 'ranking_created': False,
        'completed_reviews': len(complete), 'pending_reviews': pending,
        'pending_reviews_meaning': 'All saved unsuccessful, unfinished or not-started review attempts, including historical failures of logical jobs that later completed. This list is not the number of unfinished logical Student or evaluation jobs. student_status refers to study.json jobs[run_id].student_run; reviewed_student identifies the actual evaluation input when recorded.',
        'actual_blender_operations': dict(operations), 'total_blender_tool_calls': sum(operations.values()),
        'diagnostic_images': sum(len(row['diagnostic_delivery_checks']) for row in complete),
        'all_recorded_diagnostic_images_verified_in_later_model_input': all(check['verified_later_model_input']
            for row in complete for check in row['diagnostic_delivery_checks']),
        'total_completed_review_model_requests': sum(row['cost'].get('model_requests', 0) for row in complete),
        'per_run': complete}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('completed_reviews', 'total_blender_tool_calls',
        'actual_blender_operations', 'diagnostic_images', 'all_recorded_diagnostic_images_verified_in_later_model_input',
        'total_completed_review_model_requests', 'pending_reviews')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    summarize(args.root.resolve(), args.output or args.root / 'analysis/human_review_usage.json')
