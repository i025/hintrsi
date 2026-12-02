"""Run the fixed single-scene evaluator with an explicitly selected frozen library."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'human_aligned_evaluator'))
from evaluator import evaluate


def run(configuration):
    config = json.loads(Path(configuration).read_text())
    student = Path(config['student_run']).resolve()
    reference = next((p for p in (student / 'inputs/reference.png', student / 'workspace/reference.png') if p.is_file()), None)
    scene = student / 'workspace/scene.blend'
    render = student / 'workspace/final.png'
    output = Path(config['output_directory']).resolve()
    delivery = {'reference': reference is not None, 'scene': scene.is_file(), 'final_render': render.is_file()}
    if not all(delivery.values()):
        output.mkdir(parents=True, exist_ok=False)
        result = {'status': 'skipped', 'reason': 'Missing reference image, student scene or delivered final render.',
                  'result': None, 'delivery': delivery, 'review_family': config['review_family'],
                  'actual_library': str(Path(config['library']).resolve())}
        (output / 'integration_result.json').write_text(json.dumps(result, indent=2))
        return result
    budget = dict(config['budget'], blind_capability_version=True, integration={'enabled': True})
    feedback = evaluate(reference, scene, config['library'], output, budget, render)
    result = {'status': feedback['status'], 'result': feedback,
              'delivery': delivery,
              'evidence_index': str(output / 'evidence_index.json'),
              'run_summary': str(output / 'run_summary.json'),
              'review_family': config['review_family'],
              'actual_library': str(Path(config['library']).resolve()),
              'score_mapping': None, 'preference_mapping': None,
              'note': 'Independent single-image evaluator observations, not human labels or a validated preference score.'}
    (output / 'integration_result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.input), ensure_ascii=False))


if __name__ == '__main__':
    main()
