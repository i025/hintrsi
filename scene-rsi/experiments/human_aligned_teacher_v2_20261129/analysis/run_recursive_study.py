"""Finite monitored research sequence; decisions use frozen development-only rules."""
import subprocess
import time
from datetime import datetime,timezone
from pathlib import Path
from reviews import ROOT,read,write,addition

PYTHON='/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python'
def run(*args):
    print('STAGE',args,flush=True);subprocess.run([PYTHON,*args],cwd=ROOT,check=True)
def wait(name):
    jobs=read(ROOT/'configs/jobs'/(name+'.json'))
    while not all(read(Path(j['directory'])/'status.json',{}).get('finished_at') for j in jobs):time.sleep(3)
def retry(name):
    target=name+'_technical_retries'
    run('analysis/prepare_technical_retries.py',str(ROOT/'configs/jobs'/(name+'.json')),'--name',target)
    run('-u','analysis/run_jobs.py',str(ROOT/'configs/jobs'/(target+'.json')),'--workers','4','--port-base','21705','--cpu-base','80')

def main():
    wait('source_candidates');wait('baseline_mechanisms')
    retry('source_candidates');retry('baseline_mechanisms')
    run('analysis/select_teacher.py','--round','1','--parent','T3','--candidates','A_R1,B_R1,C_R1')
    parent=read(ROOT/'analysis/selection/round_1.json')['retained']
    for number in [2,3]:
        condition='R'+str(number)
        run('analysis/prepare_recursive_learning.py','--round',str(number),'--previous',str(number-1))
        run('-u','analysis/run_jobs.py','configs/jobs/learning_'+condition+'.json','--workers','1','--port-base','21695','--cpu-base','88')
        actual=ROOT/'learning/runs'/condition/'workspace/candidate/teacher.md'
        if not actual.exists():
            # Preserve a real failed round; do not manufacture an operational candidate.
            previous=read(ROOT/'analysis/selection'/('round_'+str(number-1)+'.json'))
            write(ROOT/'analysis/selection'/('round_'+str(number)+'.json'),dict(previous,round=str(number),parent=parent,retained=parent,candidates=[],reason='Actual learner produced no operational artifact; failed round retained, parent unchanged.'))
            continue
        run('analysis/freeze_candidate.py',condition)
        run('analysis/prepare_functional_check.py',condition)
        run('-u','analysis/run_jobs.py','configs/jobs/functional_'+condition+'.json','--workers','1','--port-base','21695','--cpu-base','88')
        run('analysis/prepare_candidate_suite.py','--conditions',condition,'--name','recursive_'+condition)
        run('-u','analysis/run_jobs.py','configs/jobs/recursive_'+condition+'.json','--workers','4','--port-base','21675','--cpu-base','88')
        retry('recursive_'+condition)
        run('analysis/select_teacher.py','--round',str(number),'--parent',parent,'--candidates',condition)
        parent=read(ROOT/'analysis/selection'/('round_'+str(number)+'.json'))['retained']
    path=ROOT/'teachers/FINAL_V2';path.mkdir(parents=True)
    (path/'teacher.md').write_text(addition(parent))
    parent_config=read(ROOT/'configs/candidates'/(parent+'.json'),{})
    write(ROOT/'configs/candidates/FINAL_V2.json',{'condition':'FINAL_V2','retained_from':parent,'instruction_path':str(path/'teacher.md'),
        'artifact_directory':parent_config.get('artifact_directory',str(path)),'executable_files':parent_config.get('executable_files',[]),
        'entrypoint_words':len(addition(parent).split()),'artifact_present':True,'audit_issues':[],
        'interpretation':'Final retained operational artifact; may equal an earlier Teacher if all proposals were rejected.'})
    freeze={'frozen_at_utc':datetime.now(timezone.utc).isoformat(),'condition':'FINAL_V2','retained_from':parent,'max_rounds':3,
        'independent_answers_used':False,'source_candidate_conditions':['A_R1','B_R1','C_R1'], 'core_baselines':['T0','T1','T2','T3'],
        'no_revision_after_holdout':True,'student_pilot_initial_states':'configs/pilot_initial_states.json'}
    write(ROOT/'configs/final_teacher_freeze.json',freeze)
    print('FINAL FROZEN',freeze,flush=True)
    run('analysis/prepare_evaluations.py','--conditions','T0,T1,T2,T3,A_R1,B_R1,C_R1,FINAL_V2','--split','independent','--list-name','independent_frozen','--include-progress')
    # Pilot guidance can be prepared now, but is launched separately to keep resource accounting clear.
    run('analysis/prepare_pilot.py','guidance','--final','FINAL_V2')

if __name__=='__main__':main()
