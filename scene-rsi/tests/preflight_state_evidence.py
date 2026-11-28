"""Prepare real historical evidence views and open their files; never run models."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'harness')]
from rsi_evidence import read, trajectory_catalog
from run_rsi import run_evidence
from run_capability_acquisition import write
import run_research_agent as research
from preflight_information_flow import probe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    natural = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1'
    pool = ROOT / 'experiments/experiment_02_teacher_guided_exploration/runs'
    cases = [('natural', natural), ('checkpoint', pool / 'S01-E3-R1'),
             ('candidates', pool / 'S02-E4-R1'), ('python_errors', pool / 'S03-E4-R1')]
    heldout = read(ROOT / 'configs/scenes.json')['scenes'][2]['reference']
    gt = read(ROOT / 'configs/scenes.json')['scenes'][0]['blend']
    other = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R2'
    rows = []
    for name, run in cases:
        # Select the actual per-run technical result explicitly, not an entire
        # experiment report containing other runs or GT correspondences.
        result = run / 'analysis/technical/result.json'
        evaluations = [str(result)] if result.is_file() else []
        catalog = trajectory_catalog([run], {str(run): evaluations})
        directory = output / name
        write(directory / 'catalog.json', catalog)
        roles = []
        for role in ['states', 'alignment']:
            inputs = {'trajectories': catalog}
            if role == 'states':
                inputs['gaps'] = None
            else:
                inputs.update(states=None, states_status='not_executed_engineering_input_preflight_only')
            path = directory / role
            configuration = {'role': role, 'library': None, 'inputs': inputs,
                'evidence': run_evidence(run, evaluations), 'development_gt': [], 'gt_authorized': False,
                'budget': {'seconds': 60, 'calls': 1, 'cpus': '0', 'port': 19961},
                'source_scope': {'trajectory_sources': [str(run)], 'gt_sources': [], 'history_records': [],
                    'external_evidence': evaluations, 'visible_evidence': run_evidence(run, evaluations)}}
            research.prepare(path, configuration)
            facts = catalog[0]['evidence_records']
            required = {row['path']: list(Path(row['path']).read_bytes()[:32])
                for row in facts if row['available'] and Path(row['path']).is_file()}
            checks = {'role': role, 'required': required, 'forbidden_files': [gt],
                'forbidden_runs': [str(other)], 'raw_gt_allowed': False, 'heldout': heldout, 'host_root': str(ROOT)}
            actual = probe(path, checks)
            roles.append({'role': role, 'directory': str(path), 'probe': actual,
                'input': str(path / 'inputs/research.json'), 'invocation': str(path / 'inputs/invocation.json')})
        rows.append({'case': name, 'run': str(run), 'roles': roles,
            'executions': len(catalog[0]['executions']), 'facts': len(catalog[0]['evidence_records'])})
    write(output / 'verification.json', {'kind': 'real_historical_files_and_isolated_reads_not_model_or_research_results',
        'cases': rows, 'new_model_calls': 0, 'new_student_runs': 0, 'new_blender_executions': 0,
        'alignment_semantic_output': None, 'states_semantic_output': None})
    print(json.dumps({'cases': len(rows), 'role_views': sum(len(row['roles']) for row in rows),
        'indexed_opens': sum(role['probe']['indexed_files_readable'] for row in rows for role in row['roles'])}))


if __name__ == '__main__':
    main()
