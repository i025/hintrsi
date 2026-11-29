"""Wait for this experiment's finite baseline batch, then run bounded retry and learning."""
import subprocess
import time
from reviews import ROOT,read
PYTHON='/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'
def run(*args):
    result=subprocess.run([PYTHON,*args],cwd=ROOT)
    if result.returncode:raise RuntimeError('Stage failed: '+str(args))
jobs=read(ROOT/'configs/jobs/development_baselines.json')
while not all(read(ROOT/j['directory']/'status.json',{}).get('finished_at') for j in jobs):time.sleep(3)
run('analysis/prepare_technical_retries.py','configs/jobs/development_baselines.json','--name','development_baseline_retries')
run('-u','analysis/run_jobs.py','configs/jobs/development_baseline_retries.json','--workers','2','--port-base','21670','--cpu-base','88')
run('analysis/prepare_source_learning.py')
run('-u','analysis/run_jobs.py','configs/jobs/source_learning.json','--workers','3','--port-base','21675','--cpu-base','88')
