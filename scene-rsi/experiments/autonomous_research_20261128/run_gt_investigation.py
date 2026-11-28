"""Run a real isolated GT research role, with only explicitly granted development GT."""
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi')
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'harness'), str(ROOT / 'analysis')]
from run_capability_acquisition import write
from rsi_evidence import read, trajectory_catalog
from run_rsi import run_evidence
import run_research_agent as research

OUT = HERE / 'gt_investigation_01'
run = ROOT / 'experiments/experiment_01_natural_trajectories/runs/S01-R1'
scene = ROOT / 'data/evaluation_gt/office/office_s1210607561/scene.blend'
evidence = run_evidence(run)
config = {'role': 'gt', 'library': None,
    'inputs': {'gaps': None, 'hypotheses': None, 'trajectories': trajectory_catalog([run]),
               'purpose': 'Investigate useful transferable technical knowledge from the explicitly granted development reference; distinguish direct queries from hypotheses.'},
    'budget': {'seconds': 600, 'calls': 20, 'cpus': [40, 41, 42, 43], 'port': 20113},
    'evidence': evidence, 'development_gt': [str(scene)], 'gt_authorized': True,
    'source_scope': {'trajectory_sources': [str(run)], 'gt_sources': [str(scene)],
                     'history_records': [], 'external_evidence': [], 'visible_evidence': evidence}}
research.prepare(OUT, config)
start = time.time()
with (HERE / 'gt_dispatch.log').open('wb') as log:
    process = subprocess.run(['nice', '-n', '15', sys.executable, '-B',
        str(ROOT / 'harness/run_research_agent.py'), 'run', '--directory', str(OUT)],
        stdout=log, stderr=subprocess.STDOUT)
write(HERE / 'gt_dispatch.json', {'return_code': process.returncode, 'seconds': time.time() - start,
    'output_status': read(OUT / 'research.json', {}).get('output_status'),
    'interpretation': 'GT findings and tool linkage require independent review of actual commands, source path and outputs.'})
