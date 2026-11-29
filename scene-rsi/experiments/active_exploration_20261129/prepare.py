"""Prepare independent 2x2 acquisition sessions on the existing research runner."""
import argparse
import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
import run_research_agent as research

CONDITIONS = {
    'A': {'phased': False, 'problem': False, 'cpus': list(range(80, 84)), 'port': 21420},
    'B': {'phased': True, 'problem': False, 'cpus': list(range(84, 88)), 'port': 21421},
    'C': {'phased': False, 'problem': True, 'cpus': list(range(88, 92)), 'port': 21422},
    'D': {'phased': True, 'problem': True, 'cpus': list(range(92, 96)), 'port': 21423},
}


def prepare(repetition):
    base_file = ROOT / 'experiments/knowledge_to_capability_20261129/acquisition/new_prompt_low/input.json'
    base = json.loads(base_file.read_text())
    problem = (OUT / 'explicit_problem.txt').read_text()
    original = (ROOT / 'configs/rsi_prompts/acquisition.txt').read_text()
    phased = (ROOT / 'configs/rsi_prompts/active_exploration.txt').read_text() + original
    assert base['role'] == 'acquisition' and len(base['evidence']) == 247
    assert not base.get('development_gt') and not base.get('gt_authorized')
    assert all(Path(path).exists() for path in base['evidence'])
    prepared = []
    for name, setting in CONDITIONS.items():
        config = copy.deepcopy(base)
        config['reasoning_effort'] = 'low'
        config['budget'] = {'seconds': 1200, 'calls': 30, 'cpus': setting['cpus'], 'port': setting['port']}
        if setting['problem']:
            config['inputs']['externally_identified_research_problem'] = problem
        directory = OUT / 'runs' / name / ('R%02d' % repetition)
        research.prepare(directory, config)
        index = json.loads((directory / 'inputs/evidence_index.json').read_text())
        assert (directory / 'evidence/014/capture/blender_1795799717516542165/command.json').is_file()
        assert (directory / 'evidence/014/capture/blender_1795799717516542165/stdout.log').is_file()
        forbidden = ['/evaluation_gt/', '/human_alignment/', '/human_review/', '/private_mapping/', '/backend_home/']
        assert all(not any(part in str(row).lower() for part in forbidden) for row in index['files'])
        invocation_path = directory / 'inputs/invocation.json'
        invocation = json.loads(invocation_path.read_text())
        if setting['phased']:
            assert invocation['prompt'].startswith(original)
            invocation['prompt'] = phased + invocation['prompt'][len(original):]
            invocation_path.write_text(json.dumps(invocation, indent=2) + '\n')
            (directory / 'session/inputs/prompt.txt').write_text(invocation['prompt'])
        prepared.append({'condition': name, 'repetition': repetition, 'phased': setting['phased'],
                         'problem_provided': setting['problem'], 'directory': str(directory),
                         'evidence_selections': len(config['evidence']), 'evidence_files': len(index['files']),
                         'budget': config['budget']})
    (OUT / ('preflight_R%02d.json' % repetition)).write_text(json.dumps(prepared, indent=2) + '\n')
    print(json.dumps(prepared, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repetition', type=int, default=1)
    prepare(parser.parse_args().repetition)
