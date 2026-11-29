"""Continue the prior States result through independent research roles."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis'), str(HERE / 'integrated')]
from run_integrated import configuration
from run_capability_acquisition import write
from rsi_evidence import read
from contrast_evidence import contrast_input, link_ctcd_evidence
import run_research_agent as research

PRIOR = HERE / 'modular_history_retry01/states'
BUDGET = {'seconds': 600, 'calls': 20, 'cpus': [32, 33, 34, 35], 'port': 20101}


def prepare(directory):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    shared = configuration()
    previous = read(PRIOR / 'input.json', {})
    if (previous.get('inputs', {}).get('trajectories') != shared['inputs']['trajectories']
            or set(previous.get('evidence', [])) != set(shared['evidence'])
            or previous.get('development_gt') or shared['development_gt']):
        raise ValueError('Saved States and integrated configuration have different evidence.')
    original = read(PRIOR / 'research.json', {})
    states = read(PRIOR / 'evidence_linkage.json', None)
    costs = read(PRIOR / 'costs.json', None)
    if original.get('output_status') != 'available' or not isinstance(states, dict) or not costs:
        raise ValueError('The prior States output or cost record is unavailable.')
    write(directory / 'catalog.json', shared['inputs']['trajectories'])
    write(directory / 'states_raw_output.json', original['output'])
    write(directory / 'states_linked.json', states)
    write(directory / 'states_costs.json', costs)
    write(directory / 'protocol.json', {
        'kind': 'real_research_continuation',
        'prior_states': str(PRIOR),
        'prior_states_costs': costs,
        'source_runs': shared['source_scope']['trajectory_sources'],
        'evidence': shared['evidence'], 'development_gt': [], 'initial_library': None,
        'role_budget': BUDGET, 'roles': ['states', 'alignment', 'ctcd', 'acquisition'],
        'total_max_role_seconds': 2400, 'total_max_model_calls': 80,
        'comparison_budget_note': 'Four independent per-role caps versus one shared integrated cap; actual use is separately reported.',
        'interpretation': 'Feasibility only; the two exploratory trajectories were teacher-guided.'})
    write(directory / 'status.json', {'status': 'prepared', 'completed_roles': ['states'],
                                      'pending_roles': ['alignment', 'ctcd', 'acquisition']})
    return directory


def role(directory, name, inputs, extra_evidence=()):
    directory = Path(directory)
    shared = configuration()
    evidence = list(dict.fromkeys(shared['evidence'] + list(extra_evidence)))
    scope = dict(shared['source_scope'])
    scope['visible_evidence'] = evidence
    config = {'role': name, 'library': None, 'inputs': inputs, 'budget': BUDGET,
              'evidence': evidence, 'development_gt': [], 'gt_authorized': False,
              'source_scope': scope}
    destination = directory / name
    research.prepare(destination, config)
    start = time.time()
    with (directory / (name + '_dispatch.log')).open('wb') as log:
        process = subprocess.run(['nice', '-n', '15', sys.executable, '-B',
            str(ROOT / 'harness/run_research_agent.py'), 'run', '--directory', str(destination)],
            stdout=log, stderr=subprocess.STDOUT)
    record = read(destination / 'research.json', {})
    write(directory / (name + '_dispatch.json'), {'return_code': process.returncode,
        'seconds': time.time() - start, 'output_status': record.get('output_status')})
    return record.get('output'), destination, process.returncode


def run(directory):
    directory = Path(directory).resolve()
    status = read(directory / 'status.json', {})
    if status.get('status') != 'prepared':
        raise FileExistsError('A continuation attempt is not rerun.')
    states = read(directory / 'states_linked.json', None)
    catalog = read(directory / 'catalog.json', None)
    completed = ['states']
    write(directory / 'status.json', {'status': 'running', 'completed_roles': completed})
    try:
        alignment, path, code = role(directory, 'alignment', {'states': states, 'trajectories': catalog})
        if code or not isinstance(alignment, dict):
            raise RuntimeError('Alignment did not return a usable JSON result.')
        completed.append('alignment')
        comparisons = contrast_input(states, alignment, catalog)
        comparison_path = directory / 'expanded_comparisons.json'
        write(comparison_path, comparisons)
        ctcd, path, code = role(directory, 'ctcd', {'gaps': None, 'comparisons': comparisons, 'teacher': None})
        if code or not isinstance(ctcd, dict):
            raise RuntimeError('CTCD did not return a usable JSON result.')
        linked = link_ctcd_evidence(ctcd, comparisons, read(path / 'inputs/evidence_index.json', {}))
        write(path / 'evidence_linkage.json', linked)
        completed.append('ctcd')
        acquisition = {'context': None, 'gaps': None, 'teacher': None, 'knowledge': linked,
                       'gt': None, 'knowledge_source': 'trajectory', 'evaluations': None,
                       'retention_requirements': None, 'total_costs': None,
                       'comparison_evidence': str(comparison_path),
                       'guidance_sources': configuration()['inputs']['guidance_sources']}
        result, path, code = role(directory, 'acquisition', acquisition, [str(comparison_path)])
        if code or not isinstance(result, dict):
            raise RuntimeError('Acquisition did not return a usable JSON result.')
        completed.append('acquisition')
        write(directory / 'status.json', {'status': 'completed', 'completed_roles': completed,
            'candidate_directory': str(path / 'candidate/library') if (path / 'candidate/library').is_dir() else None,
            'decision': result.get('decision'),
            'interpretation': 'Candidate generation alone is not independent validation or promotion.'})
    except BaseException as error:
        write(directory / 'status.json', {'status': 'interrupted' if isinstance(error, (KeyboardInterrupt, SystemExit)) else 'failed',
            'completed_roles': completed, 'error_type': type(error).__name__, 'error': str(error)})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'run'])
    parser.add_argument('--directory', type=Path, required=True)
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare(args.directory)
    else:
        run(args.directory)


if __name__ == '__main__':
    main()
