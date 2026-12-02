"""Continue an unanswered provider-limited human review using its remaining budget."""
import argparse
import copy
import json
import math
from pathlib import Path
import shutil
import signal

import run_comparison as study

VERSION = 'V023'
COPIED_RECORDS = ['input.json', 'evaluation.json', 'technical.json', 'costs.json',
                  'reference.png', 'assistant_visual_review.json']


def plan(control, label):
    """Read the actual failed attempt; this function does not create a continuation."""
    job = control.record['jobs'][label]
    previous = Path(job['evaluation_directory'])
    review = previous / 'human_review/review'
    original = study.rsi.read(review.parent / 'input.json')
    summary = study.rsi.read(review / 'run_summary.json')
    state = study.rsi.read(review / 'runtime/status.json')
    requests = study.rsi.complete_rows(review / 'runtime/bridge/model_requests.jsonl')
    responses = study.rsi.complete_rows(review / 'runtime/bridge/model_responses.jsonl')
    errors = study.rsi.complete_rows(review / 'runtime/bridge/model_errors.jsonl')
    limited = any('usage limit' in row.get('error', '').lower() for row in errors)
    if (summary['status'] != 'failed' or responses or not requests or not limited
            or not state['owned_processes_stopped'] or summary['tool_calls']):
        raise ValueError('Continue only a stopped provider-limited review with no response or inspection.')
    budget = dict(original['budget'])
    used_seconds = math.ceil(summary['elapsed_seconds'])
    budget['model_calls'] -= len(requests)
    budget['seconds'] -= used_seconds
    if budget['model_calls'] <= 0 or budget['seconds'] <= 0:
        raise ValueError('No original human-review budget remains.')
    output = previous.with_name(previous.name + '-human-continued-01')
    return {'kind': 'human_review_continuation_after_provider_limit', 'implementation_version': VERSION,
        'previous_evaluation': str(previous), 'output_directory': str(output),
        'previous_review': str(review), 'previous_feedback': str(previous / 'feedback.json'),
        'previous_integration_result': str(review / 'integration_result.json'),
        'original_input': original, 'original_budget': original['budget'], 'remaining_budget': budget,
        'previous_model_requests': len(requests), 'previous_model_responses': len(responses),
        'previous_elapsed_seconds': summary['elapsed_seconds'], 'charged_previous_seconds': used_seconds,
        'previous_usage_missing_requests': summary['usage_missing_requests'],
        'technical_reused_from': str(previous / 'technical.json'),
        'visual_reused_from': str(previous / 'visual'), 'costs_reused_from': str(previous / 'costs.json'),
        'student_reexecuted': False, 'technical_reexecuted': False, 'visual_reexecuted': False,
        'context': 'Fresh blind evaluator session with the same actual Student and frozen J; no prior feedback or scores are supplied.',
        'budget_note': 'Charge the full failed evaluator duration, rounded up, including setup and collection. Unreported tokens remain unknown.'}


def resume(arm, label):
    control = study.controller(arm)
    continuation = plan(control, label)
    job = control.record['jobs'][label]
    planned = next(row for row in control.record['planned_jobs'] if row['id'] == label)
    previous = Path(continuation['previous_evaluation'])
    output = Path(continuation['output_directory'])
    output.mkdir(exist_ok=False)
    continuation.update(status='prepared', previous_job=copy.deepcopy(job), previous_plan=copy.deepcopy(planned))
    for name in COPIED_RECORDS:
        if (previous / name).is_file():
            shutil.copy2(previous / name, output / name)
    feedback = study.rsi.read(previous / 'feedback.json')
    feedback['human_review'] = {'status': 'not_started', 'result': None}
    feedback['continuation'] = continuation
    study.write(output / 'feedback.json', feedback)
    study.write(output / 'continuation.json', continuation)
    job.setdefault('prior_evaluation_directories', []).append(str(previous))
    job['evaluation_directory'] = str(output)
    job['human_review_continuation'] = str(output / 'continuation.json')
    job['status'] = planned['status'] = 'continuing_human_review'
    prior_session = str(previous / 'human_review/review/runtime')
    if prior_session not in control.record.setdefault('execution_sessions', []):
        control.record['execution_sessions'].append(prior_session)
    settings = control.config['human_review']
    original = continuation['original_input']
    control.config['human_review'] = dict(settings, library=original['library'],
        family=original['review_family'], budget=continuation['remaining_budget'])
    control.save()
    try:
        continuation['status'] = 'started'
        study.write(output / 'continuation.json', continuation)
        control.human_review(job, output)
        integration = study.rsi.read(output / 'human_review/review/integration_result.json', {})
        continuation['status'] = integration.get('status', 'unavailable')
        job['status'] = ('finished_with_errors' if job['errors'] or continuation['status'] in
                         ('failed', 'unavailable') else 'finished')
        planned['status'] = job['status']
    except BaseException as error:
        continuation.update(status='stopped', error={'type': type(error).__name__, 'message': str(error)})
        job['status'] = planned['status'] = 'stopped'
        raise
    finally:
        control.config['human_review'] = settings
        continuation['new_review'] = str(output / 'human_review/review')
        study.write(output / 'continuation.json', continuation)
        feedback = study.rsi.read(output / 'feedback.json')
        feedback['continuation'] = continuation
        study.write(output / 'feedback.json', feedback)
        costs = study.rsi.read(output / 'costs.json', {})
        costs['reused_from'] = str(previous / 'costs.json')
        costs['human_review_attempts'] = [
            {'session': str(Path(path) / 'runtime'), 'summary': str(Path(path) / 'run_summary.json')}
            for path in [continuation['previous_review'], continuation['new_review']]]
        costs['accounting_note'] = 'Student, technical and RGB entries are reused evidence, not new execution. Study totals count each original session once, including both human-review attempts.'
        study.write(output / 'costs.json', costs)
        control.observe()
        study.collect(control)
        control.save()
    return continuation


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'run'])
    parser.add_argument('--arm', choices=list(study.MODELS), required=True)
    parser.add_argument('--label', required=True)
    args = parser.parse_args()

    def stop(number, frame):
        raise SystemExit(128 + number)

    signal.signal(signal.SIGTERM, stop)
    if args.action == 'plan':
        control = study.ComparisonController(study.HERE / args.arm / 'study')
        result = plan(control, args.label)
    else:
        result = resume(args.arm, args.label)
    print(json.dumps(result, ensure_ascii=False, indent=2))
