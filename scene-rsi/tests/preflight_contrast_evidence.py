"""Prepare role inputs from historical facts and synthetic declarations; no model calls."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'tests')]
from rsi_evidence import trajectory_catalog
from trajectory_execution import link_semantic_evidence
from contrast_evidence import contrast_input, link_ctcd_evidence
from run_rsi import run_evidence
from run_capability_acquisition import write
from preflight_information_flow import probe
import run_research_agent as research
import json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True)
    natural = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1'
    exploration = ROOT / 'experiments/experiment_02_teacher_guided_exploration'
    runs = [natural] + [exploration / 'runs' / name for name in ['S01-E3-R1', 'S01-E4-R1', 'S02-E4-R1', 'S03-E4-R1']]
    teacher = exploration / 'prompts/S01-E4.txt'
    evaluation = natural / 'analysis/technical/result.json'
    catalog = trajectory_catalog(runs, {str(natural): [str(evaluation)]})
    write(output / 'catalog.json', catalog)
    # These are opaque wiring labels tied to real executions, not semantic findings.
    ids = [('R1', 2), ('R1', 3), ('R3', 1), ('R3', 2), ('R4', 2), ('R4', 3),
           ('R5', 2), ('R5', 3), ('R5', 1)]
    transitions = [{'id': 'SYNTHETIC-T' + str(n), 'trajectory_id': trajectory,
        'before': None, 'after': None, 'action': 'ENGINEERING_ONLY',
        'evidence_ids': [trajectory + '-X' + str(index)]} for n, (trajectory, index) in enumerate(ids, 1)]
    synthetic_states = link_semantic_evidence({'kind': 'ENGINEERING_ONLY_NOT_RESEARCH', 'states': [],
        'transitions': transitions, 'limitations': 'No semantic annotations generated.'}, catalog)
    groups = [{'id': 'SYNTHETIC-G' + str(n), 'transition_ids': ['SYNTHETIC-T' + str(a), 'SYNTHETIC-T' + str(b)]}
              for n, (a, b) in enumerate([(1, 2), (3, 4), (5, 6), (7, 8), (8, 9)], 1)]
    alignment = {'kind': 'ENGINEERING_ONLY_NOT_RESEARCH', 'groups': groups, 'unmatched': []}
    comparisons = contrast_input(synthetic_states, alignment, catalog)
    synthetic_hypotheses = {'kind': 'ENGINEERING_ONLY_NOT_RESEARCH', 'hypotheses': [
        {'id': 'SYNTHETIC-H' + str(n), 'alignment_group_ids': [group['id']],
         'transition_ids': group['transition_ids'],
         'evidence_ids': [transitions[int(value.split('T')[-1])-1]['evidence_ids'][0] for value in group['transition_ids']],
         'capability_hypothesis': 'ENGINEERING_ONLY_NO_KNOWLEDGE', 'knowledge_origins': []}
        for n, group in enumerate(groups, 1)]}
    linked = link_ctcd_evidence(synthetic_hypotheses, comparisons)
    write(output / 'synthetic_states.json', synthetic_states)
    write(output / 'synthetic_alignment.json', alignment)
    write(output / 'synthetic_comparisons.json', comparisons)
    write(output / 'synthetic_ctcd_linkage.json', linked)
    paths = []
    for run in runs:
        paths.extend(run_evidence(run, [str(evaluation)] if run == natural else []))
    paths.append(str(teacher))
    heldout = json.loads((ROOT / 'configs/scenes.json').read_text())['scenes'][2]['reference']
    gt = json.loads((ROOT / 'configs/scenes.json').read_text())['scenes'][0]['blend']
    inputs = {'alignment': {'states': synthetic_states, 'trajectories': catalog},
              'ctcd': {'gaps': None, 'comparisons': comparisons, 'teacher': None},
              'acquisition': {'knowledge': linked, 'gaps': None, 'teacher': None, 'gt': None}}
    records = []
    for role, payload in inputs.items():
        directory = output / role
        config = {'role': role, 'library': None, 'inputs': payload, 'evidence': paths,
            'development_gt': [], 'gt_authorized': False, 'budget': {'seconds': 60, 'calls': 1, 'cpus': '0', 'port': 19961},
            'source_scope': {'trajectory_sources': [str(p) for p in runs], 'gt_sources': [],
                'history_records': [], 'external_evidence': [str(teacher)], 'visible_evidence': paths}}
        research.prepare(directory, config)
        index = json.loads((directory / 'inputs/evidence_index.json').read_text())
        required = {row['source']: list(Path(row['source']).read_bytes()[:32]) for row in index['files']
                    if row['available'] and row['source'] == str(teacher)}
        for row in catalog:
            for fact in row['evidence_records']:
                path = Path(fact['path']) if fact['path'] else None
                if fact['available'] and path and path.is_file():
                    required[str(path)] = list(path.read_bytes()[:32])
        checks = {'role': role, 'required': required, 'forbidden_files': [gt],
            'forbidden_runs': [str(ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R2')],
            'raw_gt_allowed': False, 'heldout': heldout, 'host_root': str(ROOT)}
        records.append({'role': role, 'directory': str(directory), 'probe': probe(directory, checks)})
    write(output / 'verification.json', {'kind': 'ENGINEERING_ONLY_NOT_RESEARCH', 'runs': [str(p) for p in runs],
        'role_views': records, 'model_calls': 0, 'student_runs': 0, 'blender_executions': 0,
        'semantic_outputs': 'synthetic placeholders only', 'explicit_teacher_evidence': str(teacher)})
    print(json.dumps({'cases': len(runs), 'role_views': len(records),
        'indexed_opens': sum(row['probe']['indexed_files_readable'] for row in records)}))


if __name__ == '__main__':
    main()
