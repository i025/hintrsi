"""Prepare independent local validation for a selected, actually changed candidate."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
import run_research_agent as research
from rsi_evidence import library_form

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--study', type=Path, required=True)
parser.add_argument('--condition', choices=list('ABCD'), required=True)
parser.add_argument('--repetition', type=int, required=True)
parser.add_argument('--port', type=int, required=True)
parser.add_argument('--cpu-start', type=int, required=True)
args = parser.parse_args()
attempt = args.study / 'runs' / args.condition / ('R%02d' % args.repetition)
record = json.loads((attempt / 'research.json').read_text())
assert record['status'] == 'collected' and record['output']['decision'] == 'modify'
parent, candidate = attempt / 'initial/library', attempt / 'candidate/library'
def files(folder):
    return {str(path.relative_to(folder)): path.read_bytes() for path in folder.rglob('*') if path.is_file()}
changes = sorted(name for name in set(files(parent)) | set(files(candidate)) if files(parent).get(name) != files(candidate).get(name))
assert changes and library_form(candidate)['eligible']
retention = json.loads((attempt / 'inputs/research.json').read_text()).get('retention_requirements', [])
config = {'role': 'functional_validation', 'library': str(candidate),
          'inputs': {'acquisition': record['output'], 'parent_library': str(parent),
                     'candidate_library': str(candidate), 'retention_requirements': retention,
                     'representation': 'executable', 'paired_full_library': str(candidate)},
          'evidence': [str(candidate), str(parent)], 'development_gt': [], 'gt_authorized': False,
          'reasoning_effort': 'high',
          'budget': {'seconds': 900, 'calls': 30, 'cpus': list(range(args.cpu_start, args.cpu_start + 4)), 'port': args.port},
          'source_scope': {'visible_evidence': [str(candidate), str(parent)],
                           'note': 'Only the candidate and its parent are mounted; write independent validation scripts.'}}
directory = args.study / 'validation' / args.condition / ('R%02d' % args.repetition)
research.prepare(directory, config)
print(json.dumps({'directory': str(directory), 'actual_changed_files': changes,
                  'form_check': library_form(candidate), 'budget': config['budget']}, indent=2))
