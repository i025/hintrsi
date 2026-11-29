"""Prepare, but do not execute, independent validation of completed acquisition runs."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
OUT = ROOT / 'experiments/knowledge_to_capability_20261129'
CONDITIONS = {
    'old_prompt_low': (range(48, 56), 21320),
    'new_prompt_low': (range(56, 64), 21321),
    'new_prompt_high': (range(64, 72), 21322),
}


def read(path):
    return json.loads(path.read_text())


def files(directory):
    return {str(path.relative_to(directory)): path.read_bytes()
            for path in directory.rglob('*') if path.is_file()
            and not (path.parent.name == '__pycache__' and path.suffix == '.pyc')}


def assess(attempt):
    """Do not infer an acquisition decision from the existence of changed files."""
    record_file = attempt / 'research.json'
    if not record_file.exists():
        return {'status': 'pending', 'reason': 'Acquisition record is absent.'}
    record = read(record_file)
    if record.get('status') != 'collected':
        return {'status': 'pending', 'reason': 'Acquisition has not finished collection.'}
    parent, candidate = attempt / 'initial/library', attempt / 'candidate/library'
    output = record.get('output')
    if not isinstance(output, dict):
        return {'status': 'skipped', 'reason': 'No valid acquisition decision was collected.'}
    if output.get('decision') != 'modify':
        return {'status': 'skipped', 'reason': 'Acquisition did not decide to modify.',
                'decision': output.get('decision')}
    if not parent.is_dir() or not candidate.is_dir():
        return {'status': 'skipped', 'reason': 'The recorded parent or candidate library is unavailable.'}
    old, new = files(parent), files(candidate)
    changes = sorted(name for name in set(old) | set(new) if old.get(name) != new.get(name))
    if not changes:
        return {'status': 'skipped', 'reason': 'The candidate has no actual file changes.',
                'decision': output.get('decision')}
    return {'status': 'eligible_for_form_check', 'changes': changes, 'output': output,
            'parent': str(parent), 'candidate': str(candidate)}


def prepare(condition):
    sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
    import run_research_agent as research
    from rsi_evidence import library_form

    attempt = OUT / 'acquisition' / condition
    result = assess(attempt)
    if result['status'] == 'pending':
        return result
    marker = OUT / 'functional_validation_preparation' / (condition + '.json')
    destination = OUT / 'functional_validation' / condition
    if marker.exists() or destination.exists():
        return {'status': 'already_recorded', 'marker': str(marker), 'directory': str(destination)}
    if result['status'] == 'eligible_for_form_check':
        form = library_form(result['candidate'])
        if not form['eligible']:
            result = {'status': 'skipped', 'reason': 'Candidate fails the unchanged public-library form gate.',
                      'form_check': form, 'changes': result['changes']}
        else:
            acquisition_inputs = read(attempt / 'inputs/research.json')
            cpus, port = CONDITIONS[condition]
            parent, candidate = result['parent'], result['candidate']
            config = {'role': 'functional_validation', 'library': candidate,
                      'inputs': {'acquisition': result['output'], 'parent_library': parent,
                                 'retention_requirements': acquisition_inputs.get('retention_requirements', []),
                                 'candidate_library': candidate, 'representation': 'executable',
                                 'paired_full_library': candidate},
                      'budget': {'seconds': 900, 'calls': 30, 'cpus': list(cpus), 'port': port},
                      'evidence': [candidate, parent], 'development_gt': [], 'gt_authorized': False,
                      'reasoning_effort': 'high',
                      'source_scope': {'visible_evidence': [candidate, parent],
                                       'note': 'Candidate and actual parent snapshot only; no GT or peer candidates.'}}
            research.prepare(destination, config)
            result = {'status': 'prepared', 'directory': str(destination), 'changes': result['changes'],
                      'form_check': form, 'configuration': config,
                      'run_command': str(ROOT / 'harness/run_research_agent.py') + ' run --directory ' + str(destination)}
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    return result


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        attempt = Path(tmp)
        assert assess(attempt)['status'] == 'pending'
        (attempt / 'research.json').write_text(json.dumps({'status': 'started'}))
        assert assess(attempt)['status'] == 'pending'
        (attempt / 'research.json').write_text(json.dumps({'status': 'collected', 'output': {'decision': 'modify'}}))
        assert assess(attempt)['status'] == 'skipped'
        for library in ['initial/library', 'candidate/library']:
            folder = attempt / library
            folder.mkdir(parents=True)
            (folder / 'SKILL.md').write_text('parent')
        assert assess(attempt)['reason'] == 'The candidate has no actual file changes.'
        (attempt / 'candidate/library/SKILL.md').write_text('modified')
        assert assess(attempt)['changes'] == ['SKILL.md']
        (attempt / 'research.json').write_text(json.dumps({'status': 'collected', 'output': {'decision': 'no_change'}}))
        assert assess(attempt)['status'] == 'skipped'
    print('Offline preparation classification checks passed; no models called.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--condition', choices=CONDITIONS)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    for condition in [args.condition] if args.condition else CONDITIONS:
        print(json.dumps({'condition': condition, **prepare(condition)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
