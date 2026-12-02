"""Reuse the previously reviewed evaluation-only continuation within the remaining budget."""
import argparse
from pathlib import Path
import shutil
import signal

import run_comparison as study
from continue_batch import finish_interrupted_evaluation


def resume(arm, label, phase="rgb"):
    control = study.controller(arm)
    job = control.record['jobs'][label]
    previous = Path(job['evaluation_directory'])
    planned = next(row for row in control.record['planned_jobs'] if row['id'] == label)
    interruption = {key: planned[key] for key in ('id', 'status', 'error') if key in planned}
    planned.setdefault('interruptions', []).append(interruption)
    planned['status'] = 'continuing_evaluation'
    job['continuation'] = ('unstarted_human_review_only' if phase == 'unstarted-human'
                           else 'evaluation_only_remaining_original_budget')
    control.save()
    try:
        if phase == 'unstarted-human':
            state = study.rsi.read(previous / 'visual/session/status.json')
            if state.get('status') != 'completed' or (previous / 'human_review').exists():
                raise ValueError('This continuation requires completed RGB evaluation and no human-review attempt.')
            study.write(previous / 'human_review_continuation.json', {
                'kind': 'unstarted_human_review_after_external_stop',
                'student_reexecuted': False, 'technical_reexecuted': False,
                'visual_reexecuted': False, 'prior_human_requests': 0,
                'human_budget': control.config['human_review']['budget'],
                'interruption': interruption, 'implementation_version': 'V015'})
            control.human_review(job, previous)
            job['status'] = 'finished_with_errors' if job['errors'] else 'finished'
        else:
            finish_interrupted_evaluation(control, job)
            target = Path(job['evaluation_directory']) / 'assistant_visual_review.json'
            shutil.copy2(previous / 'assistant_visual_review.json', target)
        planned['status'] = job['status']
    finally:
        control.observe()
        study.collect(control)
        control.save()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arm', choices=list(study.MODELS), required=True)
    parser.add_argument('--label', required=True)
    parser.add_argument('--phase', choices=['rgb', 'unstarted-human'], default='rgb')
    args = parser.parse_args()
    def stop(number, frame):
        raise SystemExit(128 + number)
    signal.signal(signal.SIGTERM, stop)
    resume(args.arm, args.label, args.phase)
