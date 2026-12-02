"""Reuse the previously reviewed evaluation-only continuation within the remaining budget."""
import argparse
from pathlib import Path
import shutil
import signal

import run_comparison as study
from continue_batch import finish_interrupted_evaluation


def resume(arm, label):
    control = study.controller(arm)
    job = control.record['jobs'][label]
    previous = Path(job['evaluation_directory'])
    planned = next(row for row in control.record['planned_jobs'] if row['id'] == label)
    interruption = dict(planned)
    planned.setdefault('interruptions', []).append(interruption)
    planned['status'] = 'continuing_evaluation'
    job['continuation'] = 'evaluation_only_remaining_original_budget'
    control.save()
    try:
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
    args = parser.parse_args()
    def stop(number, frame):
        raise SystemExit(128 + number)
    signal.signal(signal.SIGTERM, stop)
    resume(args.arm, args.label)
