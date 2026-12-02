"""One recorded recovery of unanswered transport failures; never select by result."""
import argparse
import copy
import json
import math
from pathlib import Path
import shutil
import signal
import sys

import run_comparison as study

VERSION = 'V024'


def transport_failure(session, provider_limit=False):
    session = Path(session)
    requests = study.rsi.complete_rows(session / 'bridge/model_requests.jsonl')
    responses = study.rsi.complete_rows(session / 'bridge/model_responses.jsonl')
    errors = study.rsi.complete_rows(session / 'bridge/model_errors.jsonl')
    state = study.rsi.read(session / 'status.json')
    marker = 'usage limit' if provider_limit else 'workspace routing discovery failed'
    if (not requests or responses or len(errors) != len(requests)
            or not all(marker in row['error'].lower() for row in errors)
            or not state['owned_processes_stopped'] or state['blender_executions']):
        raise ValueError('Recovery requires a stopped transport failure with no model response or Blender execution.')
    return {'session': str(session), 'requests': len(requests), 'responses': 0,
        'errors': len(errors), 'total_seconds': state['total_seconds'],
        'model_errors': str(session / 'bridge/model_errors.jsonl'), 'tokens': None,
        'usage_note': 'All transport attempts remain counted; unanswered provider tokens are unknown.'}


def plan(control, label, phase):
    job = control.record['jobs'][label]
    previous = Path(job['evaluation_directory'])
    value = {'kind': 'workspace_routing_failure_recovery', 'implementation_version': VERSION,
        'phase': phase, 'previous_evaluation': str(previous),
        'output_evaluation': str(previous.with_name('evaluation-continued-01')),
        'technical_reexecuted': phase == 'student',
        'retry_policy': 'One explicit engineering continuation, not repeated sampling or selection by quality. Global and branch budgets remain enforced by the existing controller.'}
    if phase == 'student':
        student = Path(job['student_run'])
        failure = transport_failure(student)
        original = study.rsi.read(student / 'input.json')
        budget = dict(original['budget'])
        budget['seconds'] -= math.ceil(failure['total_seconds'])
        budget['calls'] -= failure['requests']
        if budget['seconds'] <= 0 or budget['calls'] <= 0:
            raise ValueError('No original Student budget remains.')
        value.update(previous_student=str(student), output_student=str(student.with_name('student-continued-01')),
            original_input=original, original_budget=original['budget'], remaining_budget=budget,
            prior_transport_attempts=[failure], request_slots_reset=False)
    else:
        provider_limit = phase == 'quota-evaluation'
        visual = transport_failure(previous / 'visual/session', provider_limit)
        human = transport_failure(previous / 'human_review/review/runtime', provider_limit)
        original = study.rsi.read(previous / 'input.json')
        original_human = study.rsi.read(previous / 'human_review/input.json')
        summary = study.rsi.read(previous / 'human_review/review/run_summary.json')
        if summary['tool_calls']:
            raise ValueError('The original human review already inspected the scene.')
        budget, human_budget = dict(original['budget']), dict(original_human['budget'])
        budget['visual_seconds'] -= math.ceil(visual['total_seconds'])
        human_budget['seconds'] -= math.ceil(summary['elapsed_seconds'])
        if budget['visual_seconds'] <= 0 or human_budget['seconds'] <= 0:
            raise ValueError('No original evaluation time remains.')
        value.update(original_input=original, original_human_input=original_human,
            original_budget=original['budget'], remaining_budget=budget,
            original_human_budget=original_human['budget'], remaining_human_budget=human_budget,
            previous_human_elapsed_seconds=summary['elapsed_seconds'], prior_transport_attempts=[visual, human],
            request_slots_reset=True, engineering_extra_request_slots={
                'visual': budget['visual_calls'], 'human_review': human_budget['model_calls']},
            extra_request_note='Engineering recovery under the user instruction to finish the planned experiments; restores original request caps only after zero-response transport failures; prior time and all requests remain charged.',
            technical_reused_from=str(previous / 'technical.json'), student_reexecuted=False)
        if provider_limit:
            budget['visual_calls'] -= visual['requests']
            human_budget['model_calls'] -= human['requests']
            if budget['visual_calls'] <= 0 or human_budget['model_calls'] <= 0:
                raise ValueError('No original evaluation request budget remains.')
            value.update(kind='paired_evaluation_continuation_after_provider_limit',
                implementation_version='V028', request_slots_reset=False,
                engineering_extra_request_slots={'visual': 0, 'human_review': 0},
                extra_request_note='Use only the original remaining time and requests for both blind evaluators. All prior provider-limit attempts remain charged; no additional request or time budget is granted.')
    return value


def prepare_student(control, label, value):
    """Use the failed session's frozen inputs, not a newer Hint or reconstruction."""
    previous, output = Path(value['previous_student']), Path(value['output_student'])
    if output.exists() or Path(value['output_evaluation']).exists():
        raise FileExistsError('The recorded continuation is not rerun.')
    configuration = dict(value['original_input'], output_directory=str(output),
        budget=value['remaining_budget'], implementation_version=VERSION,
        reference_image=str(previous / 'inputs/reference.png'),
        checkpoint=str(previous / 'checkpoint'), frozen_view=str(previous / 'frozen_view.json'),
        capability_library=str(previous / 'library'), hint_file=str(previous / 'inputs/hint.txt'))
    source = output.with_name(output.name + '-input.json')
    study.write(source, configuration)
    study.run_student.prepare(source)
    job = control.record['jobs'][label]
    job.setdefault('prior_student_runs', []).append(str(previous))
    job['student_run'] = str(output)
    job['source_configuration'] = str(source)
    for session in [str(previous), str(output)]:
        if session not in control.record.setdefault('execution_sessions', []):
            control.record['execution_sessions'].append(session)
    return output / 'continuation.json'


def continue_evaluation(control, job, value):
    previous, output = Path(value['previous_evaluation']), Path(value['output_evaluation'])
    if output.exists():
        raise FileExistsError('The recorded continuation is not rerun.')
    source = output.with_name(output.name + '-input.json')
    study.write(source, dict(value['original_input'], output_directory=str(output),
                             budget=value['remaining_budget']))
    study.rsi.evaluation.prepare(source)
    shutil.copy2(previous / 'technical.json', output / 'technical.json')
    if (previous / 'assistant_visual_review.json').is_file():
        shutil.copy2(previous / 'assistant_visual_review.json', output / 'assistant_visual_review.json')
    study.write(output / 'continuation.json', value)
    for session in [row['session'] for row in value['prior_transport_attempts']] + [str(output / 'visual/session')]:
        if session not in control.record.setdefault('execution_sessions', []):
            control.record['execution_sessions'].append(session)
    control.save()
    budget = value['remaining_budget']
    try:
        control.launch(job['job_id'] + '-visual-transport-continued',
            [sys.executable, '-B', str(study.SOURCE / 'analysis/evaluate_student.py'),
             'visual', '--directory', str(output)], budget['visual_calls'], budget['visual_seconds'])
    finally:
        feedback = study.rsi.evaluation.collect(output)
        feedback['continuation'] = value
        feedback['evaluator_evidence']['technical'] = str(previous / 'technical')
        feedback['costs']['technical'] = dict(feedback['costs']['technical'],
            record=str(previous / 'technical.json'), reused_from=str(previous / 'technical.json'))
        study.write(output / 'feedback.json', feedback)
        study.write(output / 'costs.json', feedback['costs'])
    original = value['original_human_input']
    control.config['human_review'] = dict(control.config['human_review'],
        library=original['library'], family=original['review_family'], budget=value['remaining_human_budget'])
    control.human_review(job, output)
    job['status'] = 'finished_with_errors' if job['errors'] else 'finished'


def resume(arm, label, phase):
    control = study.controller(arm)
    value = plan(control, label, phase)
    job = control.record['jobs'][label]
    planned = next(row for row in control.record['planned_jobs'] if row['id'] == label)
    settings = copy.deepcopy(control.config)
    value.update(previous_job=copy.deepcopy(job), previous_plan=copy.deepcopy(planned), status='prepared')
    if phase == 'student':
        record_path = prepare_student(control, label, value)
        control.config['budgets']['student'] = value['remaining_budget']
    else:
        record_path = Path(value['output_evaluation']).with_name('transport-evaluation-continuation.json')
        if Path(value['output_evaluation']).exists() or record_path.exists():
            raise FileExistsError('The recorded continuation is not rerun.')
    job.setdefault('prior_evaluation_directories', []).append(value['previous_evaluation'])
    job['evaluation_directory'] = value['output_evaluation']
    job['transport_continuation'] = str(record_path)
    job['status'] = planned['status'] = 'continuing_transport_failure'
    study.write(record_path, value)
    control.save()
    try:
        value['status'] = 'started'
        study.write(record_path, value)
        if phase == 'student':
            control.finish_job(job)
        else:
            continue_evaluation(control, job, value)
        value['status'] = job['status']
        planned['status'] = job['status']
    except BaseException as error:
        value.update(status='stopped', error={'type': type(error).__name__, 'message': str(error)})
        job['status'] = planned['status'] = 'stopped'
        raise
    finally:
        control.config = settings
        study.write(record_path, value)
        evaluation = Path(value['output_evaluation'])
        if evaluation.is_dir():
            study.write(evaluation / 'continuation.json', value)
            feedback = study.rsi.read(evaluation / 'feedback.json')
            if feedback is not None:
                feedback['continuation'] = value
                study.write(evaluation / 'feedback.json', feedback)
        control.observe()
        study.collect(control)
        control.save()
    return value


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['plan', 'run'])
    parser.add_argument('--phase', choices=['student', 'evaluation', 'quota-evaluation'], required=True)
    parser.add_argument('--arm', choices=list(study.MODELS), required=True)
    parser.add_argument('--label', required=True)
    args = parser.parse_args()

    def stop(number, frame):
        raise SystemExit(128 + number)

    signal.signal(signal.SIGTERM, stop)
    if args.action == 'plan':
        control = study.ComparisonController(study.HERE / args.arm / 'study')
        value = plan(control, args.label, args.phase)
    else:
        value = resume(args.arm, args.label, args.phase)
    print(json.dumps(value, ensure_ascii=False, indent=2))
