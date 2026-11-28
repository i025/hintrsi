"""Offline evidence-linkage test using real catalogs and synthetic claims."""
import json
from pathlib import Path
import tempfile
import run_integrated as integrated

base = Path(__file__).resolve().parent
source = base / 'session_03/inputs'
inputs = json.loads((source / 'research.json').read_text())
index = json.loads((source / 'evidence_index.json').read_text())
assert len(inputs['trajectories']) == 3
catalog = inputs['trajectories']
assert inputs['gt'] is None and not index['selections'].get('development_gt')
assert len(inputs['guidance_sources']) == 2
for source_hint in inputs['guidance_sources']:
    assert any(row['source'] == source_hint and row['available'] for row in index['files'])

# Synthetic labels exercise references only; they are not research findings.
states = {'states': [], 'transitions': [
    {'id': 'synthetic-T1', 'trajectory_id': catalog[0]['id'], 'before': None, 'after': None,
     'action': 'engineering fixture', 'evidence_ids': ['R1-X2']},
    {'id': 'synthetic-T2', 'trajectory_id': catalog[1]['id'], 'before': None, 'after': None,
     'action': 'engineering fixture', 'evidence_ids': ['R2-X2']}]}
alignment = {'groups': [{'id': 'synthetic-G1', 'transition_ids': ['synthetic-T1', 'synthetic-T2']}], 'unmatched': []}
ctcd = {'hypotheses': [{'id': 'synthetic-H1', 'alignment_group_ids':['synthetic-G1'],
                        'transition_ids':['synthetic-T1', 'synthetic-T2'],
                        'evidence_ids':['R1-X2', 'R2-X2', 'nonexistent-fact']}], 'limitations': ['engineering fixture']}
with tempfile.TemporaryDirectory(prefix='integrated-link-test-') as tmp:
    root = Path(tmp)
    (root / 'inputs').mkdir()
    (root / 'session/workspace/research').mkdir(parents=True)
    integrated.write(root / 'inputs/research.json', inputs)
    integrated.write(root / 'inputs/evidence_index.json', index)
    for name, value in [('states', states), ('alignment', alignment), ('ctcd', ctcd)]:
        integrated.write(root / ('session/workspace/research/' + name + '.json'), value)
    integrated.link(root)
    output = integrated.read(root / 'evidence_linkage/ctcd.json')
    comparison = integrated.read(root / 'evidence_linkage/expanded_comparisons.json')
    assert len(comparison['comparison_groups']) == 1
    assert output['hypotheses'][0]['contrast_evidence_linkage']['status'] == 'unresolved_hypothesis'
    assert 'nonexistent-fact' in str(output['hypotheses'][0]['contrast_evidence_linkage'])
record = {'kind':'offline_synthetic_linkage_test_not_research', 'result':'passed',
          'real_trajectory_count':3, 'gt_mounted':False,
          'checks':['real evidence inputs', 'partial states retained', 'two attempts mapped', 'invalid fact remains unresolved']}
(base / 'test_link.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record, indent=2))
