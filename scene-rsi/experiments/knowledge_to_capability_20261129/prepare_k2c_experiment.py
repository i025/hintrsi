import copy
import json
import shutil
import sys
from pathlib import Path

root = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
retry = Path('/srv/lab-disks/disk2/users/xymo/Documents/Codex/2026-11-18/files-mentioned-by-the-user-hint/r2_posthoc_retry_01')
out = root / 'experiments/knowledge_to_capability_20261129'
sys.path[:0] = [str(root / 'harness'), str(root / 'analysis')]
import run_research_agent as research

configuration = json.loads((retry / 'acquisition_frozen_configuration.json').read_text())
extra = [
    root / 'experiments/autonomous_research_resume_20261129/a3_rsi/rounds/R002/research/gaps/inputs/evidence_index.json',
    root / 'experiments/autonomous_research_resume_20261129/a3_rsi/rounds/R002/teachers/T1/teacher/inputs/evidence_index.json',
    retry / 'alignment/inputs/evidence_index.json',
    retry / 'ctcd/inputs/evidence_index.json',
]
assert len(configuration['evidence']) == 243 and all(p.is_file() for p in extra)
configuration['evidence'].extend(map(str, extra))
configuration['inputs']['historical_index_note'] = (
    'Historical /evidence/NNN paths in upstream outputs belong to the session that produced each output, '
    'not necessarily to this session. The original evidence indexes for the gaps, teacher, alignment, '
    'and CTCD sessions are respectively /evidence/244/evidence_index.json, /evidence/245/evidence_index.json, '
    '/evidence/246/evidence_index.json, and /evidence/247/evidence_index.json. To locate a cited file, '
    'first use the appropriate historical index to identify its recorded source, then find that source in '
    '/research/evidence_index.json and open its current available path. If the source is absent or '
    'unavailable in the current index, it is not accessible here; historical path strings and index entries '
    'do not grant access. Do not guess a mapping when the producing session is unclear.'
)
assert not configuration.get('development_gt') and not configuration.get('gt_authorized')
old_prompt = (retry / 'acquisition_source_snapshot/configs/rsi_prompts/acquisition.txt').read_text()
new_prompt = (root / 'configs/rsi_prompts/acquisition.txt').read_text()
snapshot = out / 'source_snapshot'
snapshot.mkdir()
for part in ['harness', 'sdk', 'configs']:
    shutil.copytree(root / part, snapshot / part, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
(out / 'old_acquisition_prompt.txt').write_text(old_prompt)
(out / 'new_acquisition_prompt.txt').write_text(new_prompt)
prepared = []
for name, effort, cpus, port in [
    ('old_prompt_low', 'low', list(range(48, 56)), 21310),
    ('new_prompt_low', 'low', list(range(56, 64)), 21311),
    ('new_prompt_high', 'high', list(range(64, 72)), 21312),
]:
    cfg = copy.deepcopy(configuration)
    cfg['reasoning_effort'] = effort
    cfg['budget'] = {'seconds': 1200, 'calls': 30, 'cpus': cpus, 'port': port}
    directory = out / 'acquisition' / name
    research.prepare(directory, cfg)
    invocation_path = directory / 'inputs/invocation.json'
    invocation = json.loads(invocation_path.read_text())
    if name == 'old_prompt_low':
        assert invocation['prompt'].startswith(new_prompt)
        invocation['prompt'] = old_prompt + invocation['prompt'][len(new_prompt):]
        invocation_path.write_text(json.dumps(invocation, indent=2) + '\n')
        (directory / 'session/inputs/prompt.txt').write_text(invocation['prompt'])
    index = json.loads((directory / 'inputs/evidence_index.json').read_text())
    forbidden = ['/evaluation_gt/', '/human_alignment/', '/human_review/', '/private_mapping/', '/backend_home/']
    assert all(not any(part in str(row).lower() for part in forbidden) for row in index['files'])
    for i in range(244, 248):
        assert (directory / 'evidence' / f'{i:03}' / 'evidence_index.json').is_file()
    prepared.append({'condition': name, 'effort': effort, 'evidence_files': len(index['files']),
                     'evidence_selections': len(cfg['evidence']), 'budget': cfg['budget'],
                     'invocation': str(invocation_path)})
invocations = [json.loads((out / 'acquisition' / row['condition'] / 'inputs/invocation.json').read_text()) for row in prepared]
assert invocations[1]['prompt'] == invocations[2]['prompt']
assert invocations[0]['prompt'] != invocations[1]['prompt']
(out / 'preflight.json').write_text(json.dumps({'conditions': prepared, 'same_new_prompt': True,
    'same_library_inputs_evidence': True, 'raw_gt_mount': False, 'human_label_mount': False}, indent=2) + '\n')
print(json.dumps(prepared, indent=2))
