"""Finish recorded evaluations with the frozen entry points; never rerun students."""
import argparse
import copy
import datetime
import json
import math
from pathlib import Path
import signal
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import run_comparison as study


def read(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def rows(path):
    return study.rsi.complete_rows(path)


def plans(arm):
    control = study.ComparisonController(ROOT / arm / 'study')
    result = []
    for label, job in control.record['jobs'].items():
        previous = Path(job['evaluation_directory'])
        review = previous / 'human_review/review'
        if read(review / 'integration_result.json', {}).get('status') == 'complete':
            continue
        settings = control.config['human_review']
        source = read(previous / 'human_review/input.json', {
            'student_run': job['student_run'], 'library': settings['library'],
            'review_family': settings['family'], 'budget': settings['budget']})
        budget = copy.deepcopy(source['budget'])
        state = read(review / 'runtime/status.json', {})
        requests = rows(review / 'runtime/bridge/model_requests.jsonl')
        responses = rows(review / 'runtime/bridge/model_responses.jsonl')
        charged_seconds = 0
        if state:
            if responses:
                raise ValueError('Do not silently replay an evaluator with substantive responses: ' + str(review))
            invocation = read(review / 'invocation.json')['argv']
            supervisor_seconds = int(invocation[invocation.index('--seconds') + 1])
            charged_seconds = math.ceil(state['total_seconds']) + max(0, budget['seconds'] - supervisor_seconds)
            budget['seconds'] -= charged_seconds
            budget['model_calls'] -= len(requests)
        if budget['seconds'] <= 0 or budget['model_calls'] <= 0:
            raise ValueError('No original human-review budget remains.')
        destination = HERE / arm / label / 'human'
        configuration = dict(source, output_directory=str(destination), budget=budget)
        result.append({'id': arm + '-' + label + '-human', 'kind': 'human', 'arm': arm,
            'label': label, 'status': 'not_started', 'output': str(destination),
            'original_review': str(review), 'original_budget': source['budget'],
            'charged_previous_seconds': charged_seconds, 'previous_requests': len(requests),
            'previous_responses': len(responses), 'configuration': configuration,
            'student_reexecuted': False, 'technical_reexecuted': False,
            'context': 'Fresh blind evaluation of the same delivered scene with the frozen J; no previous conclusions supplied.'})
    if arm == 'astra':
        previous = Path(control.record['jobs']['F01']['evaluation_directory'])
        config = read(previous / 'input.json')
        config.update(output_directory=str(HERE / arm / 'F01/rgb'), items=['visual'])
        result.append({'id': 'astra-F01-rgb', 'kind': 'rgb', 'arm': arm, 'label': 'F01',
            'status': 'not_started', 'output': config['output_directory'], 'configuration': config,
            'original_review': str(previous / 'visual'), 'student_reexecuted': False,
            'technical_reexecuted': False, 'additional_engineering_budget': config['budget'],
            'reason': 'User requested completion. Original four-call evaluator ended incomplete after delivering a score; retain both attempts, do not select by score or relabel this as unused original budget.'})
    return result


def prepare():
    result = {'version': 'HAT-V004-evaluation-completion',
        'prepared_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'authorization': 'User explicitly requested finishing the evaluations and a complete human review webpage on 2026-12-04.',
        'source_changed': False, 'models_prompts_and_standards_changed': False,
        'original_stop_record': str(ROOT / 'campaign_stop.json'),
        'jobs': [job for arm in study.MODELS for job in plans(arm)]}
    with (HERE / 'plan.json').open('x') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    return result


def quota_errors(session):
    return [row for row in rows(session / 'bridge/codex_events.jsonl')
        if row.get('event', {}).get('type') in ('error', 'turn.failed') and
        any(term in json.dumps(row['event']).lower() for term in
            ('usage limit', 'usage_limit', 'insufficient_quota', 'out of credits'))]


def run(arm):
    control = study.controller(arm)
    jobs = [copy.deepcopy(j) for j in read(HERE / 'plan.json')['jobs'] if j['arm'] == arm]
    for job in jobs:
        if (HERE / 'stop.json').exists():
            break
        output = Path(job['output'])
        record_path = output.parent / (job['kind'] + '-attempt.json')
        if record_path.exists():
            continue
        output.parent.mkdir(parents=True, exist_ok=True)
        source = output.parent / (job['kind'] + '-input.json')
        study.write(source, job['configuration'])
        session = output / ('runtime' if job['kind'] == 'human' else 'visual/session')
        control.record.setdefault('execution_sessions', []).append(str(session))
        control.save()
        job.update(status='started', started_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        study.write(record_path, job)
        try:
            if job['kind'] == 'human':
                budget = job['configuration']['budget']
                control.launch(job['id'], [sys.executable, '-B', str(study.SOURCE / 'analysis/human_review.py'),
                    '--input', str(source)], budget['model_calls'], budget['seconds'])
                job['result_status'] = read(output / 'integration_result.json', {}).get('status', 'missing')
            else:
                study.rsi.evaluation.prepare(source)
                budget = job['configuration']['budget']
                control.launch(job['id'], [sys.executable, '-B', str(study.SOURCE / 'analysis/evaluate_student.py'),
                    'visual', '--directory', str(output)], budget['visual_calls'], budget['visual_seconds'])
                study.rsi.evaluation.collect(output)
                job['result_status'] = read(output / 'feedback.json', {}).get('visual', {}).get('status', 'missing')
            job['status'] = 'finished'
        except BaseException as error:
            job.update(status='interrupted' if isinstance(error, (SystemExit, KeyboardInterrupt)) else 'failed',
                error={'type': type(error).__name__, 'message': str(error)})
            if isinstance(error, (SystemExit, KeyboardInterrupt)):
                raise
        finally:
            job['finished_at_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            job['sdk_status'] = read(session / 'status.json', {}).get('status', 'missing')
            errors = quota_errors(session)
            if errors:
                study.write(HERE / 'stop.json', {'reason': 'Actual provider quota error', 'errors': errors})
            study.write(record_path, job)
            control.observe()
            control.save()
        print(json.dumps({k: job.get(k) for k in ['id', 'status', 'sdk_status', 'result_status']}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'run'])
    parser.add_argument('--arm', choices=list(study.MODELS))
    args = parser.parse_args()
    def stopped(number, frame):
        raise SystemExit(128 + number)
    signal.signal(signal.SIGTERM, stopped)
    if args.action == 'prepare':
        print(json.dumps(prepare(), ensure_ascii=False, indent=2))
    else:
        run(args.arm)
