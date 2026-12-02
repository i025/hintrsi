"""Restart one externally interrupted Gap attempt using only its remaining budget."""
import argparse
import json
from pathlib import Path
import signal

import run_comparison as study


def resume(arm, number):
    control = study.controller(arm)
    name = f'gaps-N{number:02d}'
    old = control.directory / 'research' / name
    state = study.rsi.read(old / 'session/status.json')
    original = study.rsi.read(old / 'input.json')['budget']
    requests = [json.loads(line) for line in (old / 'session/bridge/model_requests.jsonl').read_text().splitlines()]
    remaining = dict(original, calls=original['calls'] - len(requests),
                     seconds=int(original['seconds'] - state['total_seconds']))
    if state.get('status') != 'engineering_failure' or remaining['calls'] <= 0 or remaining['seconds'] <= 0:
        raise ValueError('An interrupted Gap with remaining original budget is required.')
    control.config['budgets']['roles']['gaps'] = remaining
    new_name = name + '-continued-01'
    record = {'kind': 'fresh_gap_session_after_external_interruption', 'original_attempt': str(old),
        'original_budget': original, 'consumed_requests': len(requests),
        'consumed_supervisor_seconds': state['total_seconds'], 'remaining_budget': remaining,
        'same_evidence_and_prompt_template': True, 'prior_session_memory_restored': False,
        'reason': 'External SIGTERM interrupted the previous research session before an output was saved.',
        'implementation_version': 'V017'}
    study.write(control.directory / (new_name + '.json'), record)
    control.record['research_stages'][name]['continued_attempt'] = str(control.directory / 'research' / new_name)
    control.save()
    try:
        output = study.direct(control, number, stage_name=new_name) / 'result.json'
        if output.is_file():
            control.record['research_stages'][name]['continued_output'] = str(output)
            record['output'] = str(output)
        else:
            record['output'] = None
    finally:
        study.write(control.directory / (new_name + '.json'), record)
        control.observe()
        control.save()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arm', required=True, choices=list(study.MODELS))
    parser.add_argument('--round', type=int, required=True)
    args = parser.parse_args()
    def stop(number, frame):
        raise SystemExit(128 + number)
    signal.signal(signal.SIGTERM, stop)
    resume(args.arm, args.round)
