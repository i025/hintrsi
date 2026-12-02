"""Continue an interrupted pair without replaying a finished Student or replacing its evidence."""
import argparse
import math
from pathlib import Path
import shutil
import signal
import sys

import run_hint_loop as loop


def prepare_remaining_visual(control, job):
    previous = Path(job['evaluation_directory'])
    state = loop.rsi.read(previous / 'visual/session/status.json')
    error = loop.rsi.read(previous / 'visual/execution_error.json', {})
    feedback = loop.rsi.read(previous / 'feedback.json')
    if error.get('message') != 'Supervisor received signal 15' or feedback['visual']['result'] is not None:
        raise ValueError('Continue only the externally interrupted, unreported RGB evaluation.')
    requests = previous / 'visual/session/bridge/model_requests.jsonl'
    calls_used = len(loop.rsi.complete_rows(requests))
    original = loop.rsi.read(previous / 'input.json')
    budget = dict(original['budget'])
    budget['visual_calls'] -= calls_used
    # Charge the whole interrupted supervisor duration, including setup and cleanup.
    budget['visual_seconds'] -= math.ceil(state['total_seconds'])
    if budget['visual_calls'] <= 0 or budget['visual_seconds'] <= 0:
        raise ValueError('No original RGB evaluation budget remains.')
    output = previous.with_name(previous.name + '-continued-01')
    config = dict(original, output_directory=str(output), budget=budget)
    source = output.with_name(output.name + '-input.json')
    loop.write(source, config)
    loop.rsi.evaluation.prepare(source)
    shutil.copy2(previous / 'technical.json', output / 'technical.json')
    continuation = {'kind': 'evaluation_continuation_after_external_stop',
        'previous_evaluation': str(previous), 'previous_feedback': str(previous / 'feedback.json'),
        'technical_reused_from': str(previous / 'technical.json'),
        'original_budget': original['budget'], 'remaining_budget': budget,
        'previous_model_requests': calls_used, 'previous_supervisor_seconds': state['total_seconds'],
        'student_reexecuted': False, 'technical_reexecuted': False,
        'visual_context': 'Fresh blind RGB session; no prior scores, conditions, or interrupted model output provided.'}
    loop.write(output / 'continuation.json', continuation)
    job.setdefault('prior_evaluation_directories', []).append(str(previous))
    job['evaluation_directory'] = str(output)
    control.record.setdefault('execution_sessions', []).append(str(output / 'visual/session'))
    control.save()
    return output, continuation


def finish_interrupted_evaluation(control, job):
    output, continuation = prepare_remaining_visual(control, job)
    budget = continuation['remaining_budget']
    try:
        control.launch(job['job_id'] + '-visual-continued',
            [sys.executable, '-B', str(loop.SOURCE / 'analysis/evaluate_student.py'),
             'visual', '--directory', str(output)], budget['visual_calls'], budget['visual_seconds'])
    finally:
        feedback = loop.rsi.evaluation.collect(output)
        feedback['continuation'] = continuation
        loop.write(output / 'feedback.json', feedback)
    if control.config.get('human_review'):
        control.human_review(job, output)
    job['status'] = 'finished_with_errors' if job['errors'] else 'finished'


def resume(number):
    control = loop.controller()
    record = next(row for row in control.record['rounds'] if row['round'] == number)
    if record['status'] != 'stopped':
        raise ValueError('Use the explicitly authorized stopped pair.')
    record.setdefault('interruptions', []).append(record.pop('error'))
    record.update(status='started', continuation='01')
    planned = control.record['planned_pairs'][number - 1]
    planned['status'] = 'started'
    control.record['status'] = 'continuing'
    control.save()
    try:
        for job in record['jobs']:
            if job['status'] == 'started':
                finish_interrupted_evaluation(control, job)
            elif job['status'] == 'prepared':
                control.record.setdefault('execution_sessions', []).append(job['student_run'])
                control.save()
                control.finish_job(job)
            loop.collect_pair(control, record)
            control.save()
        record.update(status='completed', phase='paired_evaluation_completed')
        planned['status'] = 'completed'
        control.record['status'] = 'pair_evaluated'
    except BaseException as error:
        record.update(status='stopped', error={'type': type(error).__name__, 'message': str(error)})
        planned['status'] = 'stopped'
        control.record['status'] = 'stopped'
        raise
    finally:
        loop.collect_pair(control, record)
        control.observe()
        control.save()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--round', type=int, required=True)
    args = parser.parse_args()
    loop.HERE = args.directory.resolve()
    loop.STUDY = loop.HERE / 'study'

    def stop(number, frame):
        raise SystemExit(128 + number)

    signal.signal(signal.SIGTERM, stop)
    resume(args.round)
