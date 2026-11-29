"""Offline continuation plumbing test; dispatch outputs are synthetic, not research."""
import json
from pathlib import Path
import socket
import subprocess
import tempfile
from unittest.mock import patch

import run_modular_resume as resume
from isolation import command


class Result:
    returncode = 0


def fake_run(cmd, **kwargs):
    directory = Path(cmd[-1])
    path = directory / 'research.json'
    record = json.loads(path.read_text())
    outputs = {'alignment': {'groups': []}, 'ctcd': {'hypotheses': []},
               'acquisition': {'decision': 'insufficient_evidence', 'limitations': ['synthetic test']}}
    record.update(output=outputs[record['role']], output_status='available', status='collected')
    path.write_text(json.dumps(record))
    return Result()


with tempfile.TemporaryDirectory(prefix='rsi-modular-offline-') as temp:
    directory = resume.prepare(Path(temp) / 'run')
    with patch.object(resume.subprocess, 'run', side_effect=fake_run):
        resume.run(directory)
    status = json.loads((directory / 'status.json').read_text())
    assert status['status'] == 'completed'
    assert status['completed_roles'] == ['states', 'alignment', 'ctcd', 'acquisition']
    assert status['decision'] == 'insufficient_evidence'
    for role in ['alignment', 'ctcd', 'acquisition']:
        config = json.loads((directory / role / 'input.json').read_text())
        assert config['budget'] == resume.BUDGET and not config['development_gt']
    probe = '''import json, pathlib
index=json.loads(pathlib.Path('/research/evidence_index.json').read_text())
inputs=json.loads(pathlib.Path('/research/research.json').read_text())
comparison=inputs['comparison_evidence']
row=next(row for row in index['files'] if row.get('source') == comparison)
assert row['available']
assert json.loads(pathlib.Path(row['path']).read_text()) is not None
assert not pathlib.Path('/development_gt').exists()
assert not pathlib.Path('/srv/lab-disks/disk2/users/xymo/scene-rsi/experiments').exists()
print('comparison evidence readable; GT and host experiment directory absent')'''
    sock = socket.socket(socket.AF_UNIX)
    sock.bind(temp + '/proxy.sock')
    argv = command(directory / 'acquisition/session', temp + '/proxy.sock', 20)
    argv = argv[:argv.index('--') + 1] + ['/opt/python/bin/python3.12', '-c', probe]
    result = subprocess.run(argv, text=True, capture_output=True)
    sock.close()
    print(json.dumps({'kind': 'offline_synthetic_no_model_calls', 'roles': status['completed_roles'],
        'budget_per_role': resume.BUDGET, 'isolated_probe_returncode': result.returncode,
        'isolated_probe_stdout': result.stdout, 'isolated_probe_stderr': result.stderr}, indent=2))
    if result.returncode:
        raise SystemExit(result.returncode)
