"""Resume after the actual empty-output-folder packaging error; no rerun of core data."""
import time
from pathlib import Path
from reviews import ROOT,read
from run_frozen_study import run,retry,browser

def main():
    jobs=read(ROOT/'configs/jobs/independent_frozen.json')
    while not all(read(Path(j['directory'])/'status.json',{}).get('finished_at') for j in jobs):time.sleep(3)
    retry('independent_frozen')
    run('-u','analysis/assess_pilot.py','--initial','--manifest','configs/pilot_blind_supplement_initial_states.json')
    run('-u','analysis/run_jobs.py','configs/jobs/pilot_supplement_guidance.json','--workers','3','--port-base','21805','--cpu-base','80')
    retry('pilot_supplement_guidance')
    run('analysis/prepare_blind_supplement.py','students')
    run('-u','analysis/run_jobs.py','configs/jobs/pilot_supplement_students.json','--workers','4','--port-base','21805','--cpu-base','80','--cpus-per-worker','4')
    run('-u','analysis/assess_pilot.py','--manifest','configs/pilot_blind_supplement_initial_states.json')
    run('analysis/pilot_adoption_evidence.py')
    run('analysis/build_batch03.py','--manifest','configs/blind_batch03_initial_states.json','--output','human_review_batch_03_blind')
    browser('human_review_batch_03_blind')
    print('FINAL_BLIND_PACKAGE_READY',ROOT/'human_review_batch_03_blind.zip',flush=True)
    run('analysis/prepare_semantic_reviews.py','--conditions','T0,T1,T2,T3,A_R1,B_R1,C_R1,FINAL_V2')
    run('-u','analysis/run_jobs.py','configs/jobs/semantic_comparisons.json','--workers','4','--port-base','21725','--cpu-base','88')
    retry('semantic_comparisons')
    run('analysis/prepare_pilot_progress_reviews.py')
    run('-u','analysis/run_jobs.py','configs/jobs/pilot_progress_reviews.json','--workers','4','--port-base','21815','--cpu-base','80')
    retry('pilot_progress_reviews')
    for script in ['validate_semantics','build_private_review','describe_label_availability','learning_evidence','attempt_metrics','audit_injection','planned_actual']:
        run('analysis/'+script+'.py')
    browser('human_review_batch_03_blind,private_case_review')
    run('analysis/write_research_report.py');run('analysis/file_inventory.py')
    print('ALL_LOCAL_EXECUTABLE_STAGES_FINISHED; review findings and publish only allowlisted content.',flush=True)

if __name__=='__main__':main()
