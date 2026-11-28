"""One SDK acquisition session for inspectable joint trajectory learning."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'harness'))
import run_research_agent as research
from run_rsi import run_evidence
from rsi_evidence import trajectory_catalog
from trajectory_execution import link_semantic_evidence
from contrast_evidence import contrast_input, link_ctcd_evidence


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def read(path):
    path = Path(path)
    return json.loads(path.read_text()) if path.is_file() else None


def configuration():
    e01 = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1'
    old = ROOT / 'experiments/experiment_02_teacher_guided_exploration'
    runs = [e01, old / 'runs/S01-E3-R1', old / 'runs/S01-E4-R1']
    hint_files = [str(old / 'prompts' / ('S01-' + name + '.txt')) for name in ('E3', 'E4')]
    evaluations = {str(run): [str(run / 'analysis/technical/result.json')]
                   for run in runs if (run / 'analysis/technical/result.json').exists()}
    evidence = list(dict.fromkeys([path for run in runs for path in run_evidence(run, evaluations.get(str(run), []))] + hint_files))
    return {'role': 'acquisition', 'library': None,
            'inputs': {'trajectories': trajectory_catalog(runs, evaluations), 'gaps': None, 'teacher': None,
                       'knowledge_source': 'trajectory', 'gt': None,
                       'guidance_sources': hint_files},
            'budget': {'seconds': 2400, 'calls': 80, 'cpus': [36, 37, 38, 39], 'port': 20105},
            'evidence': evidence, 'development_gt': [], 'gt_authorized': False,
            'source_scope': {'trajectory_sources': [str(run) for run in runs], 'gt_sources': [],
                             'initial_library': None, 'visible_evidence': evidence,
                             'scope_note': 'Three explicit historical trajectories, two actual teacher hints; no GT or held-out tasks.'}}


def prepare(directory):
    config = configuration()
    research.prepare(directory, config)
    prompt = (HERE / 'prompt.txt').read_text()
    budget = config['budget']
    prompt += '\nThe execution budget is ' + str(budget['seconds']) + ' seconds and at most ' + str(budget['calls']) + ' model requests.\n'
    prompt += 'Knowledge-source permissions are in /research/evidence_index.json; inspect and question any allowed source.\n'
    prompt += 'Map recorded host evidence paths through /research/evidence_index.json. These path strings grant no additional access.\n'
    invocation = read(directory / 'inputs/invocation.json')
    invocation['prompt'] = prompt
    write(directory / 'inputs/invocation.json', invocation)
    (directory / 'session/inputs/prompt.txt').write_text(prompt)
    record = read(directory / 'research.json')
    record['organization'] = 'integrated_states_alignment_ctcd_acquisition'
    write(directory / 'research.json', record)


def link(directory):
    directory = Path(directory)
    workspace = directory / 'session/workspace/research'
    catalog = read(directory / 'inputs/research.json')['trajectories']
    states = read(workspace / 'states.json')
    alignment = read(workspace / 'alignment.json')
    ctcd = read(workspace / 'ctcd.json')
    linked = link_semantic_evidence(states, catalog)
    expanded = contrast_input(linked, alignment, catalog)
    verified = link_ctcd_evidence(ctcd, expanded, read(directory / 'inputs/evidence_index.json'))
    out = directory / 'evidence_linkage'
    out.mkdir(exist_ok=True)
    write(out / 'semantic_states.json', linked)
    write(out / 'expanded_comparisons.json', expanded)
    write(out / 'ctcd.json', verified)
    write(out / 'status.json', {'states_available': isinstance(states, dict),
                               'alignment_available': isinstance(alignment, dict),
                               'ctcd_available': isinstance(ctcd, dict),
                               'qualification': 'Post-session reference checks; they do not validate semantic claims, methods, causation or transfer.'})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'run', 'link'])
    parser.add_argument('--directory', type=Path, required=True)
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare(args.directory)
    elif args.stage == 'run':
        try:
            research.run(args.directory)
        finally:
            link(args.directory)
    else:
        link(args.directory)


if __name__ == '__main__':
    main()
