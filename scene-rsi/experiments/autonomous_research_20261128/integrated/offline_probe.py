"""Exercise the prepared research evidence view without invoking a model."""
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
sys.path.insert(0, str(ROOT / 'harness'))
from isolation import command

p = Path(__file__).resolve().parent
session = p / 'session_03/session'
code = '''import json, pathlib
index=json.loads(pathlib.Path('/research/evidence_index.json').read_text())
research=json.loads(pathlib.Path('/research/research.json').read_text())
opened=[]
for row in index['files']:
 if row['available']:
  with open(row['path'],'rb') as f: f.read(1)
  opened.append(row['source'])
assert len(research['trajectories'])==3
assert all(p in opened for p in research['guidance_sources'])
assert not pathlib.Path('/development_gt').exists()
assert not pathlib.Path('/srv/lab-disks/disk2/users/xymo/scene-rsi/experiments').exists()
print(json.dumps({'indexed_files_opened':len(opened),'trajectories':len(research['trajectories']), 'hint_sources_read':len(research['guidance_sources']), 'gt_mount_present':False,'host_experiments_visible':False}))'''
with tempfile.TemporaryDirectory(prefix='integrated-probe-') as tmp:
    sock = socket.socket(socket.AF_UNIX)
    sock.bind(tmp + '/proxy.sock')
    argv = command(session, tmp + '/proxy.sock', 80)
    argv = argv[:argv.index('--') + 1] + ['/opt/python/bin/python3.12', '-c', code]
    result = subprocess.run(argv, text=True, capture_output=True)
    sock.close()
record = {'kind':'offline_engineering_test_no_model', 'returncode':result.returncode,
          'stdout':result.stdout, 'stderr':result.stderr}
(p / 'offline_probe.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(record, indent=2))
if result.returncode:
    raise SystemExit(result.returncode)
