"""Run the frozen Teacher's real Student pilot, blind package and final evaluation."""
import os
from pathlib import Path
import subprocess
import time
from reviews import ROOT,read

PYTHON='/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'
BROWSER_PYTHON='/srv/lab-disks/disk2/users/xymo/rsi/world_run/env/bin/python'
BROWSER_LIB='/srv/lab-disks/disk2/users/xymo/rsi/world_run/browser-libs/usr/lib/x86_64-linux-gnu'
def run(*args):
    print('STAGE',args,flush=True);subprocess.run([PYTHON,*args],cwd=ROOT,check=True)
def retry(name):
    target=name+'_technical_retries'
    run('analysis/prepare_technical_retries.py','configs/jobs/'+name+'.json','--name',target)
    run('-u','analysis/run_jobs.py','configs/jobs/'+target+'.json','--workers','4','--port-base','21735','--cpu-base','88')
def browser(pages):
    environment=dict(os.environ,LD_LIBRARY_PATH=BROWSER_LIB)
    subprocess.run([BROWSER_PYTHON,'analysis/check_review_pages.py','--pages',pages],cwd=ROOT,env=environment,check=True)

def main():
    while not (ROOT/'configs/final_teacher_freeze.json').exists() or not (ROOT/'configs/jobs/pilot_guidance.json').exists():time.sleep(3)
    run('-u','analysis/run_jobs.py','configs/jobs/pilot_guidance.json','--workers','4','--port-base','21715','--cpu-base','80')
    retry('pilot_guidance')
    # Technical retry selection is handled explicitly if any missing guidance requires it.
    run('analysis/prepare_pilot.py','students')
    run('-u','analysis/run_jobs.py','configs/jobs/pilot_students.json','--workers','4','--port-base','21715','--cpu-base','80','--cpus-per-worker','4')
    run('analysis/pilot_adoption_evidence.py')
    with (ROOT/'logs/independent_frozen_schedule.log').open('w') as log:
        holdout=subprocess.Popen([PYTHON,'-u','analysis/run_jobs.py','configs/jobs/independent_frozen.json','--workers','4','--port-base','21675','--cpu-base','88'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        run('-u','analysis/assess_pilot.py')
        run('analysis/build_batch03.py')
        browser('human_review_batch_03')
        print('THIRD_PACKAGE_READY',ROOT/'human_review_batch_03.zip',flush=True)
        if holdout.wait()!=0:raise RuntimeError('Independent schedule failed; preserve its real attempts and inspect.')
    retry('independent_frozen')
    run('analysis/prepare_semantic_reviews.py','--conditions','T0,T1,T2,T3,A_R1,B_R1,C_R1,FINAL_V2')
    run('-u','analysis/run_jobs.py','configs/jobs/semantic_comparisons.json','--workers','4','--port-base','21725','--cpu-base','88')
    retry('semantic_comparisons')
    for script in ['validate_semantics','build_private_review','describe_label_availability','learning_evidence','attempt_metrics','audit_injection','planned_actual']:
        run('analysis/'+script+'.py')
    browser('human_review_batch_03,private_case_review')
    run('analysis/write_research_report.py');run('analysis/file_inventory.py')
    print('FROZEN_STUDY_COMPLETE; Git publication still requires private-content review.',flush=True)

if __name__=='__main__':main()
