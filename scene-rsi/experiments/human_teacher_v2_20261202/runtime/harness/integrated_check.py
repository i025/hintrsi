"""Check an integrated researcher's current references without ending its SDK session."""
import argparse
import json
from pathlib import Path

from trajectory_execution import link_semantic_evidence
from contrast_evidence import contrast_input, link_ctcd_evidence, teacher_evidence


def read(path):
    return json.loads(path.read_text()) if path.is_file() else None


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def check(workspace, inputs):
    workspace, inputs = Path(workspace), Path(inputs)
    research = read(inputs / 'research.json')
    evidence_index = read(inputs / 'evidence_index.json')
    folder = workspace / 'integrated_checks'
    folder.mkdir(exist_ok=True)
    index = 1
    while (folder / str(index)).exists():
        index += 1
    output = folder / str(index)
    output.mkdir()
    records = {}
    for name in ('states', 'alignment', 'ctcd'):
        value = read(workspace / 'research' / (name + '.json'))
        records[name] = value if isinstance(value, dict) else None
        write(output / (name + '_input.json'), records[name])
    catalog = research.get('trajectories', [])
    linked = link_semantic_evidence(records['states'], catalog) if records['states'] is not None else None
    expanded = contrast_input(linked, records['alignment'], catalog, research.get('posthoc_sources'))
    expanded['teacher_evidence'] = teacher_evidence(research.get('teacher'))
    checked = link_ctcd_evidence(records['ctcd'], expanded, evidence_index)
    write(output / 'semantic_states.json', linked)
    write(output / 'expanded_comparisons.json', expanded)
    write(output / 'ctcd_checked.json', checked)
    write(output / 'status.json', {
        'states_available': records['states'] is not None,
        'alignment_available': records['alignment'] is not None,
        'ctcd_available': records['ctcd'] is not None,
        'scope': 'Citation and recorded-attempt linkage only; not semantic, causal or transfer validation.',
    })
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', default='/app')
    parser.add_argument('--inputs', default='/research')
    args = parser.parse_args()
    print(check(args.workspace, args.inputs))
