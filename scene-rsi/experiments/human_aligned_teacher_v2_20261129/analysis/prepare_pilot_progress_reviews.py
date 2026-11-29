"""Fresh T0 image-only post-hoc diagnosis, masked to Student/Teacher condition."""
import random
import shutil
from reviews import ROOT,read,write,pilot_initials
from prepare_evaluations import PROGRESS

def main():
    assert (ROOT/'configs/final_teacher_freeze.json').exists()
    rows=[]
    for row in pilot_initials():
        for condition in ['S0','S1','S2','S3']:rows.append((row,condition))
    rng=random.Random(291132);rng.shuffle(rows);jobs=[];mapping=[]
    for number,(row,condition) in enumerate(rows,1):
        ident='J'+str(number).zfill(3);student=ROOT/'pilot/students'/f'pilot-student-{row["id"]}-{condition}';seed=ROOT/'analysis/pilot_progress_inputs'/ident
        seed.mkdir(parents=True);final=student/'workspace/final.png';unified=ROOT/'pilot/assessment'/row['id']/condition/'unified.png'
        mapping.append({'id':ident,'scene':row['id'],'condition':condition,'student':str(student),'actual_final_available':final.exists()})
        final_source=final if final.exists() else unified
        if not final_source.exists():continue
        for path,name in [(row['reference'],'reference.png'),(row['render'],'A.png'),(final_source,'B.png')]:shutil.copyfile(path,seed/name)
        images=[{'path':'/app/reference.png','label':'Reference image'},{'path':'/app/A.png','label':'A: actual common initial reconstruction'},{'path':'/app/B.png','label':'B: actual final reconstruction'}]
        relationship='A is the actual initial saved reconstruction; B is the actual final render after one independent Student correction attempt. No human feedback or experimental condition is supplied. Do not assume later is better.'
        if not final.exists():relationship='A is the actual initial reconstruction. B is an assessment render of the actual scene retained when this correction attempt stopped, under the initial camera. The Student did not produce a final image; do not claim this image was Student-delivered or that an edit occurred. No experimental condition or human feedback is supplied.'
        if unified.exists():
            shutil.copyfile(unified,seed/'U.png');images.append({'path':'/app/U.png','label':'U: final scene rendered offline at the initial camera and aspect ratio'})
            relationship+=' U is an additional assessment-only view of the final saved scene under the initial camera, retaining final materials and lighting. Coordinate/scale changes can affect its comparability. Use both views to assess uncertainty; a render alone cannot prove hidden 3D changes.'
        prompt=ROOT/'prompts'/('pilot-progress-'+ident+'.txt');prompt.write_text(PROGRESS.replace('__RELATION__',relationship)+'\nThis is a fresh original image-only evaluator without learned alignment instructions. All conclusions are model-assisted diagnostics, not human truth. Do not access source code or other reviews.')
        config=ROOT/'configs/sessions'/('pilot-progress-'+ident+'.json')
        write(config,{'role':'perceptual_critic','condition':'masked_student_progress','tools':['Read','Write'],'initial_images':images,'hint_enabled':False,'persistent_capability_enabled':False})
        jobs.append({'id':'pilot-progress-'+ident,'condition':'masked_student_progress','case':ident,'mode':'progress','split':'pilot_posthoc',
            'directory':str(ROOT/'runs/pilot_progress'/('pilot-progress-'+ident)),'image':str(seed/'reference.png'),'seed':str(seed),'prompt':str(prompt),'session_config':str(config),'seconds':300,'calls':16})
    write(ROOT/'private/pilot_progress_condition_mapping.json',mapping);write(ROOT/'configs/jobs/pilot_progress_reviews.json',jobs)
    print('Prepared',len(jobs),'masked post-hoc actual Student progress reviews; no human truth supplied.')

if __name__=='__main__':main()
