"""Persist an explicit two-round offline dataflow example, never a research run."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'harness'), str(ROOT / 'analysis')]
from rsi_fixture import setup, OfflineController, LABEL, HISTORICAL, ARTIFACTS
from rsi_evidence import read, trajectory_catalog
from run_capability_acquisition import write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    started = time.monotonic()
    directory = setup(output)
    controller = OfflineController(directory)
    controller.reject_round = 2
    controller.run()
    first, second = controller.record['rounds']
    assert first['selection']['decision'] == 'accept'
    assert second['candidates'][0]['selection']['decision'] == 'reject'
    assert second['input_library'] == first['selected_library']
    assert controller.record['current_library'] == first['selected_library']
    assert len(controller.record['history']) == 2
    write(output / 'real_input_catalog.json', {'kind': 'real_existing_inputs_not_new_experiment',
        'historical_trajectories': trajectory_catalog([HISTORICAL]),
        'historical_deliverables_copied_from': str(ARTIFACTS),
        'initial_library': controller.config['initial_library'],
        'actual_reference_images': controller.config['tasks']['development'] + controller.config['tasks']['selection'],
        'actual_historical_evaluation': controller.config['evidence'],
        'historical_scene_states': [str(path) for path in (HISTORICAL / 'analysis/technical/capture').glob('*state*.json')],
        'scope': 'References, library, old trajectories, Blender captures and old evaluations actually exist. They were not regenerated or re-evaluated.'})
    write(output / 'dataflow_verification.json', {'kind': LABEL,
        'engineering_wall_seconds': time.monotonic() - started,
        'actual_modules_called': [row['label'] for row in controller.events],
        'two_rounds': [{'round': row['round'], 'input_library': row['input_library'],
            'selected_library': row['selected_library'], 'selection': row['selection'],
            'candidate_decisions': [value['selection']['decision'] for value in row['candidates']]} for row in controller.record['rounds']],
        'ctcd_expanded_input': str(directory / 'rounds/R001/research/ctcd/inputs/research.json'),
        'hypothesis_consumer': str(directory / 'rounds/R001/candidates/C01/acquisition/inputs/research.json'),
        'actual_candidate_save_and_pair_preparation': True, 'next_round_uses_selected_version': True,
        'rejected_candidate_kept': True, 'no_gt_mounted': True,
        'new_model_calls': 0, 'new_student_reconstructions': 0, 'blender_executions': 0,
        'simulated': ['All gap/teacher/state/alignment/CTCD/acquisition decisions use opaque synthetic IDs or inert markers.',
            'Functional and evaluation gates are synthetic. Reported differences are deliberately artificial and prove routing only.',
            'Historical delivery files are copied. No substantive capability was changed or acquired.'],
        'limits': 'This is a test of production preparation, evidence indexing, downstream consumption, saving and selection. It does not establish alignment accuracy, CTCD validity, functional correctness or capability growth.'})
    print(json.dumps({'output': str(output), 'two_rounds': True, 'first_candidate': 'synthetic_accept',
                      'second_candidate': 'synthetic_reject', 'new_model_calls': 0}))


if __name__ == '__main__':
    main()
