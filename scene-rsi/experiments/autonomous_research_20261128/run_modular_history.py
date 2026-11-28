"""Run real modular research roles on explicitly selected historical student evidence."""
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
from rsi_evidence import trajectory_catalog, read
from trajectory_execution import link_semantic_evidence
from contrast_evidence import contrast_input, link_ctcd_evidence
from run_rsi import run_evidence
from run_capability_acquisition import write
import run_research_agent as research

EXP = ROOT / 'experiments/experiment_02_teacher_guided_exploration'
RUNS = [ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1',
        EXP / 'runs/S01-E3-R1', EXP / 'runs/S01-E4-R1']
EVALS = {str(run): [str(run / 'analysis/technical/result.json')]
         for run in RUNS if (run / 'analysis/technical/result.json').exists()}
PATHS = []
for run in RUNS:
    PATHS.extend(run_evidence(run, EVALS.get(str(run), [])))
PATHS += [str(EXP / 'prompts/S01-E3.txt'), str(EXP / 'prompts/S01-E4.txt')]
CATALOG = trajectory_catalog(RUNS, EVALS)
BUDGET = {'seconds': 600, 'calls': 20, 'cpus': [32, 33, 34, 35], 'port': 20101}
OUT = HERE / 'modular_history_retry01'
OUT.mkdir(parents=True)
write(OUT / 'catalog.json', CATALOG)
write(OUT / 'protocol.json', {'kind': 'real_research', 'runs': [str(run) for run in RUNS],
    'knowledge_source': 'selected student trajectories, E3/E4 prompts and run-specific technical records',
    'initial_library': None, 'development_gt': [], 'role_budget': BUDGET,
    'total_max_role_seconds': 1800, 'total_max_model_calls': 60,
    'interpretation': 'Small-scale feasibility, not statistical evidence; E3/E4 are teacher-guided.'})


def role(name, inputs):
    directory = OUT / name
    config = {'role': name, 'library': None, 'inputs': inputs, 'budget': BUDGET,
              'evidence': PATHS, 'development_gt': [], 'gt_authorized': False,
              'source_scope': {'trajectory_sources': [str(run) for run in RUNS],
                  'gt_sources': [], 'external_evidence': PATHS[-2:], 'history_records': [],
                  'visible_evidence': PATHS}}
    research.prepare(directory, config)
    start = time.time()
    with (OUT / (name + '_dispatch.log')).open('wb') as log:
        process = subprocess.run(['nice', '-n', '15', sys.executable, '-B',
            str(ROOT / 'harness/run_research_agent.py'), 'run', '--directory', str(directory)],
            stdout=log, stderr=subprocess.STDOUT)
    record = read(directory / 'research.json', {})
    write(OUT / (name + '_dispatch.json'), {'return_code': process.returncode,
        'seconds': time.time() - start, 'output_status': record.get('output_status')})
    return record.get('output'), directory


try:
    states, state_path = role('states', {'trajectories': CATALOG, 'gaps': None})
    if not isinstance(states, dict):
        write(OUT / 'status.json', {'status': 'stopped', 'reason': 'States did not produce valid JSON.'})
        sys.exit(1)
    states = link_semantic_evidence(states, CATALOG)
    write(state_path / 'evidence_linkage.json', states)
    alignment, align_path = role('alignment', {'states': states, 'trajectories': CATALOG})
    if not isinstance(alignment, dict):
        write(OUT / 'status.json', {'status': 'stopped', 'reason': 'Alignment did not produce valid JSON.'})
        sys.exit(1)
    comparisons = contrast_input(states, alignment, CATALOG)
    write(OUT / 'expanded_comparisons.json', comparisons)
    ctcd, ctcd_path = role('ctcd', {'gaps': None, 'comparisons': comparisons, 'teacher': None})
    if not isinstance(ctcd, dict):
        write(OUT / 'status.json', {'status': 'stopped', 'reason': 'CTCD did not produce valid JSON.'})
        sys.exit(1)
    linked = link_ctcd_evidence(ctcd, comparisons, read(ctcd_path / 'inputs/evidence_index.json', {}))
    write(ctcd_path / 'evidence_linkage.json', linked)
    write(OUT / 'status.json', {'status': 'completed', 'states': len(states.get('states', [])),
        'transitions': len(states.get('transitions', [])), 'groups': len(alignment.get('groups', [])),
        'hypotheses': len(linked.get('hypotheses', []))})
except BaseException as error:
    write(OUT / 'status.json', {'status': 'failed', 'error_type': type(error).__name__, 'error': str(error)})
    raise
