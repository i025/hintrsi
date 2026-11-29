"""Freeze real starting states before selecting V2; later prepare actual guidance/students."""
import argparse
from pathlib import Path
import shutil
from reviews import ROOT,read,write,addition,selected

TEACHER='''Inspect this actual unfinished Student reconstruction against the reference. You may read its current source and editable .blend, run CPU Blender for technical investigation, and inspect your own diagnostic renders. No human answers, GT or other Student results are available. First identify what is visibly wrong and its priority, then distinguish supported technical causes from hypotheses using the actual source/state when useful. Do not modify the deliverable scene or solve the reconstruction for the Student. Give concise actionable correction guidance grounded in your actual inspection.
Write /app/teacher_hint.md for the Student and /app/guidance_review.json containing visible_defects:[{object,region,relation,issue,severity,priority,evidence,uncertainty}], technical_diagnoses:[], actual_investigations:[], recommended_next_changes:[], intended_verification:[], uncertainties:[]. Do not invent successful investigations. Input source is /app/build.py, scene /app/scene.blend, render /app/initial.png. Existing CPU Blender is available as blender. Tools are Bash,Read,Write,Edit,Glob,Grep. All computation must remain local. This technical-guidance mode is separate from the image-only preference comparison.'''
STUDENT='''Given the reference image and the existing editable Blender reconstruction in this workspace, inspect and improve the reconstruction as faithfully as you can. You may write and execute Blender Python code, inspect the scene, render images, and revise your implementation. Choose your own correction strategy and workflow. Use only this reference and the available local Blender environment. Do not retrieve external scene data or other reconstructions.
The common starting source is /app/build.py, editable scene /app/scene.blend, and starting render /app/initial.png. Preserve the starting scene as /app/initial.blend if you need it. Deliver executable Blender Python source, /app/scene.blend and /app/final.png. If using the starting .blend as a dependency, keep that dependency and make the executable regeneration command explicit in /app/delivery.json. Save your final files within the time budget. CPU rendering only; use at most4 Blender threads. No existing capability library, prior Student session or hidden GT is available.
__GUIDANCE__'''

def initial():
    existing=ROOT/'configs/pilot_initial_states.json'
    if existing.exists():print('PRESERVE frozen pilot states');return
    mapping=read(ROOT/'private/batch02_source_mapping.json');rows=[]
    for choice in read(ROOT/'private/pilot_source_selection.json'):
        ident=choice['source_case'];label=choice['pilot_id']
        source=ROOT/'data/development_trajectory'/ident/'a';out=ROOT/'pilot/initial'/label;out.mkdir(parents=True)
        state=next(source.glob('*.blend'));code=next((source/'code').glob('*.py'))
        for p,name in [(state,'scene.blend'),(state,'initial.blend'),(code,'build.py'),(source/'render.png','initial.png'),(ROOT/'data/blind_images'/ident/'reference.png','reference.png')]:shutil.copyfile(p,out/name)
        original=next(x for x in mapping if x['id']==ident)
        rows.append({'id':label,'source_case':ident,'source_side':'a','split':'development','execution_id':original['a']['execution_id'],
            'original_run':original['a']['run'],'source_scene':original['source_scene'],'seed':str(out),'scene':str(out/'scene.blend'),
            'source':str(out/'build.py'),'reference':str(out/'reference.png'),'render':str(out/'initial.png'),
            'selection':'Existing first saved editable Student state; fixed before source candidate evaluation; no independent answer used.'})
    write(existing,rows);print('Frozen two real Student initial states.')

def guidance(final):
    jobs=[]
    for row in read(ROOT/'configs/pilot_initial_states.json'):
        teachers=[('S1','T0'),('S2','T3')]+([('S3',final)] if final else [])
        for condition,teacher in teachers:
            jid=f'pilot-guidance-{row["id"]}-{condition}';prompt=ROOT/'prompts/pilot'/(jid+'.txt');prompt.parent.mkdir(exist_ok=True)
            extra=addition(teacher);prompt.write_text(TEACHER+('\nFrozen Teacher instructions:\n'+extra if extra else ''))
            config=ROOT/'configs/sessions'/(jid+'.json');session={'role':'teacher','condition':condition,'teacher_version':teacher,'tools':['Bash','Read','Write','Edit','Glob','Grep'],
                'hint_enabled':False,'persistent_capability_enabled':False,'initial_images':[{'path':'/app/reference.png','label':'Reference image'},{'path':'/app/initial.png','label':'Actual current Student reconstruction'}]}
            candidate=read(ROOT/'configs/candidates'/(teacher+'.json'),{})
            if candidate.get('executable_files'):session['readonly_mounts']=[{'source':candidate['artifact_directory'],'target':'/capability'}]
            write(config,session)
            jobs.append({'id':jid,'condition':condition,'case':row['id'],'mode':'guidance','teacher_version':teacher,'split':'pilot','directory':str(ROOT/'pilot/guidance'/jid),
                'image':row['reference'],'seed':row['seed'],'prompt':str(prompt),'session_config':str(config),'seconds':600,'calls':24})
    name='pilot_guidance' if final else 'pilot_guidance_historical'
    write(ROOT/'configs/jobs'/(name+'.json'),jobs);print('Prepared',len(jobs),'real technical guidance sessions.')

def students():
    jobs=[];missing=[]
    for i,row in enumerate(read(ROOT/'configs/pilot_initial_states.json')):
        conditions=['S0','S1','S2','S3'] if i==0 else ['S3','S2','S1','S0']
        for condition in conditions:
            jid=f'pilot-student-{row["id"]}-{condition}';seed=ROOT/'pilot/student_seeds'/jid
            if seed.exists():raise RuntimeError('Do not overwrite prepared Student seeds.')
            shutil.copytree(row['seed'],seed)
            explanation='No teacher guidance is provided.'
            if condition!='S0':
                guide_id=f'pilot-guidance-{row["id"]}-{condition}'
                job=next(x for x in read(ROOT/'configs/jobs/pilot_guidance.json') if x['id']==guide_id)
                path=selected(job)/'workspace/teacher_hint.md'
                if not path.exists():
                    missing.append(jid);continue
                shutil.copyfile(path,seed/'teacher_hint.md')
                explanation='The following is the actual Teacher guidance, also saved in /app/teacher_hint.md. Assess it using the actual reference and reconstruction; you decide what changes to make.\n\n'+path.read_text()
            prompt=ROOT/'prompts/pilot'/(jid+'.txt');prompt.write_text(STUDENT.replace('__GUIDANCE__',explanation))
            config=ROOT/'configs/sessions'/(jid+'.json')
            write(config,{'role':'student','condition':condition,'tools':['Bash','Read','Write','Edit','Glob','Grep'],'hint_enabled':condition!='S0','persistent_capability_enabled':False,
                'initial_images':[{'path':'/app/reference.png','label':'Reference image'},{'path':'/app/initial.png','label':'Starting reconstruction'}]})
            jobs.append({'id':jid,'condition':condition,'case':row['id'],'mode':'student','split':'pilot','directory':str(ROOT/'pilot/students'/jid),
                'image':row['reference'],'seed':str(seed),'prompt':str(prompt),'session_config':str(config),'seconds':900,'calls':64})
    write(ROOT/'configs/jobs/pilot_students.json',jobs);write(ROOT/'private/pilot_unavailable_guidance.json',missing)
    print('Prepared',len(jobs),'fresh real Student sessions; missing guidance',missing)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['initial','guidance','students']);p.add_argument('--final');a=p.parse_args()
    if a.stage=='initial':initial()
    elif a.stage=='guidance':guidance(a.final)
    else:students()
