"""Real isolated CTCD-to-Acquisition evidence lookup; all claims are engineering placeholders."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

ROOT = Path(os.environ.get('SCENE_RSI_ROOT', Path(__file__).resolve().parents[1])).resolve()
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'tests')]
from rsi_evidence import trajectory_catalog
from trajectory_execution import link_semantic_evidence
from contrast_evidence import contrast_input, link_ctcd_evidence
from run_rsi import run_evidence
from run_capability_acquisition import write
from isolation import command
import run_research_agent as research

PROBE = r'''import json
from pathlib import Path
payload=json.loads(Path('/research/research.json').read_text())
index=json.loads(Path('/research/evidence_index.json').read_text())
lookup={row['source']:row['path'] for row in index['files'] if row.get('available')}
comparison_source=payload['comparison_evidence']
comparison=json.loads(Path(lookup[comparison_source]).read_text())
hypothesis=payload['knowledge']['hypotheses'][0]
group=next(g for g in comparison['comparison_groups'] if g['alignment']['id']==hypothesis['alignment_group_ids'][0])
transitions={m['transition']['id']:m for m in group['members']}
assert set(hypothesis['transition_ids']) <= set(transitions)
assert transitions['FAKE-T1']['after']['id'] == 'FAKE-S1'
assert transitions['FAKE-T2']['before']['id'] == 'FAKE-S1'
facts={fact['id']:fact for fact in comparison['evidence_catalog']}
records=[]
for identifier in hypothesis['evidence_ids']:
    fact=facts[identifier]
    path=Path(lookup[fact['path']])
    assert path.is_file(),identifier
    if fact['locator']:
        raw=json.loads(path.read_text())
        event=json.loads(raw['trajectories']['main_agent'].splitlines()[fact['locator']['event_index']])
        block=event['message']['content'][fact['locator']['content_index']]
        if 'image_index' in fact['locator']:
            image=block['content'][fact['locator']['image_index']]
            assert image['type']=='image' and image['source']['type']=='base64'
    else:
        with path.open('rb') as stream:
            assert stream.read(1),identifier
    records.append({'id':identifier,'kind':fact['kind'],'host_source':fact['path'],'visible_path':str(path),'locator':fact['locator']})
assert {'execution','source_version','saved_scene','posthoc_state','render','sdk_tool','sdk_result','student_observation'} <= {r['kind'] for r in records}
for host in json.loads(Path('/app/forbidden.json').read_text()):
    assert not Path(host).exists(),host
    assert not any(row['source']==host or row['source'].startswith(host.rstrip('/')+'/') for row in index['files']),host
Path('/app/evidence_lookup.json').write_text(json.dumps({'kind':'ENGINEERING_ONLY_NOT_RESEARCH',
 'comparison':lookup[comparison_source], 'group':group['alignment']['id'],
 'transitions':list(transitions),'resolved_citations':records,'hidden_hosts':True,
 'new_model_calls':0,'new_student_runs':0},indent=2))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True)
    run = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1'
    catalog = trajectory_catalog([run])
    row = catalog[0]
    xs = [e for e in row['executions'] if e['id'] in ('R1-X2', 'R1-X3')]
    assert len(xs) == 2
    states = link_semantic_evidence({'kind': 'ENGINEERING_ONLY_NOT_RESEARCH',
        'states': [{'id': 'FAKE-S1', 'trajectory_id': 'R1', 'evidence_ids': ['R1-X2-S2']},
                   {'id': 'FAKE-S2', 'trajectory_id': 'R1', 'evidence_ids': ['R1-X3-S2']}],
        'transitions': [{'id': f'FAKE-T{i}', 'trajectory_id': 'R1',
                         'before': None if i == 1 else 'FAKE-S1', 'after': f'FAKE-S{i}',
                         'action': 'PLACEHOLDER', 'evidence_ids': [x['id']]}
                        for i, x in enumerate(xs, 1)]}, catalog)
    alignment = {'groups': [{'id': 'FAKE-G1', 'transition_ids': ['FAKE-T1', 'FAKE-T2']}], 'unmatched': []}
    comparisons = contrast_input(states, alignment, catalog)
    paths = run_evidence(run)
    budget = {'seconds': 60, 'calls': 1, 'cpus': '0', 'port': 19961}
    base = {'library': None, 'evidence': paths, 'development_gt': [], 'gt_authorized': False,
            'budget': budget, 'source_scope': {'trajectory_sources': [str(run)], 'gt_sources': [],
                    'history_records': [], 'external_evidence': [], 'visible_evidence': paths}}
    research.prepare(output / 'ctcd', {**base, 'role': 'ctcd', 'inputs': {'comparisons': comparisons}})
    ctcd_index = json.loads((output / 'ctcd/inputs/evidence_index.json').read_text())
    x = xs[0]
    citations = [xs[0]['id'], xs[1]['id'], x['source_versions'][0]['id'], x['render_ids'][0],
                 x['student_image_observation_ids'][0], 'R1-X2-S2', 'R1-X2-S2-Q2', x['sdk_tool_id'], x['sdk_result_ids'][0], 'R1-FINAL-Q1']
    synthetic = {'kind': 'ENGINEERING_ONLY_NOT_RESEARCH', 'hypotheses': [{'id': 'FAKE-H1',
        'alignment_group_ids': ['FAKE-G1'], 'transition_ids': ['FAKE-T1', 'FAKE-T2'],
        'evidence_ids': citations, 'evidence_explanations': {'R1-FINAL-Q1': 'ENGINEERING_ONLY contextual record'}, 'capability_hypothesis': 'PLACEHOLDER_NO_RESEARCH_KNOWLEDGE',
        'knowledge_origins': {}}]}
    linked = link_ctcd_evidence(synthetic, comparisons, ctcd_index)
    assert linked['hypotheses'][0]['contrast_evidence_linkage']['status'] == 'eligible_for_semantic_assessment', linked
    compare_file = output / 'expanded_comparisons.json'
    write(compare_file, comparisons)
    write(output / 'synthetic_ctcd_evidence_linkage.json', linked)
    paths = paths + [str(compare_file)]
    input_payload = {'knowledge': linked, 'comparison_evidence': str(compare_file), 'gaps': None,
                     'teacher': None, 'gt': None}
    research.prepare(output / 'acquisition', {**base, 'role': 'acquisition', 'inputs': input_payload,
        'evidence': paths, 'source_scope': {**base['source_scope'], 'visible_evidence': paths}})
    scenes = json.loads((ROOT / 'configs/scenes.json').read_text())['scenes']
    forbidden = [scenes[0]['blend'], scenes[2]['reference'],
                 str(ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R2')]
    # The host root cannot be mounted. Its descendants can be explicitly exposed under /evidence.
    write(output / 'acquisition/session/workspace/forbidden.json', forbidden)
    session = output / 'acquisition/session'
    with tempfile.TemporaryDirectory(prefix='rsi-ctcd-acquisition-') as temporary, socket.socket(socket.AF_UNIX) as channel:
        endpoint = Path(temporary) / 'proxy.sock'
        channel.bind(str(endpoint))
        argv = command(session, endpoint, 1)
        argv = ['nice', '-n', '15'] + argv[:argv.index('--')] + ['--', '/opt/python/bin/python3.12', '-c', PROBE]
        with (output / 'isolation_probe.log').open('wb') as log:
            subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=30)
    result = json.loads((session / 'workspace/evidence_lookup.json').read_text())
    write(output / 'verification.json', result)
    print(json.dumps({'group': result['group'], 'citations': len(result['resolved_citations']),
                      'model_calls': 0, 'student_runs': 0, 'output': str(output)}))


if __name__ == '__main__':
    main()
