"""One predeclared four-condition supplement after a labeled inspection exposure."""
import shutil
from reviews import ROOT,read,write,addition,selected
from prepare_pilot import TEACHER,STUDENT

def main():
    choice=read(ROOT/'private/blind_supplement_source_choice.json');label=choice['pilot_id'];ident=choice['source_case'];side=choice['source_side'];out=ROOT/'pilot/initial'/label
    assert not out.exists(),'Preserve supplemental starting state and all original attempts.'
    source=ROOT/'data/development_trajectory'/ident/side;out.mkdir(parents=True)
    state=next(source.glob('*.blend'));code=next((source/'code').glob('*.py'))
    for path,name in [(state,'scene.blend'),(state,'initial.blend'),(code,'build.py'),(source/'render.png','initial.png'),(ROOT/'data/blind_images'/ident/'reference.png','reference.png')]:shutil.copyfile(path,out/name)
    original=next(x for x in read(ROOT/'private/batch02_source_mapping.json') if x['id']==ident)
    row={'id':label,'source_case':ident,'source_side':side,'split':'development','execution_id':original[side]['execution_id'],
         'original_run':original[side]['run'],'source_scene':original['source_scene'],'seed':str(out),'scene':str(out/'scene.blend'),
         'source':str(out/'build.py'),'reference':str(out/'reference.png'),'render':str(out/'initial.png'),
         'scope':'blindness_supplement','selection':'Predeclared after labeled primary-office contact sheet exposure, before any holdout results read. First complete alternative office initial state; no outcome-based selection. All four conditions run once, original8 retained.'}
    write(ROOT/'configs/pilot_blind_supplement_initial_states.json',[row])
    write(ROOT/'configs/all_pilot_initial_states.json',read(ROOT/'configs/pilot_initial_states.json')+[row])
    write(ROOT/'configs/blind_batch03_initial_states.json',[row]+[x for x in read(ROOT/'configs/pilot_initial_states.json') if x['id']=='D02'])
    write(ROOT/'configs/blind_supplement_protocol.json',{'reason':'Primary office results were displayed in a condition-labeled technical contact sheet; they cannot support fully unexposed condition-blind human review.',
        'scope':'Four additional actual Student runs at one fixed alternative development office starting state, with three new actual Teachers. Original8 remain primary data.',
        'selection_fixed_before_supplement_outcomes':True,'uses_independent_human_answers':False,'teacher_versions_frozen':['T0','T3','FINAL_V2'],
        'student_seconds':900,'student_requests':64,'cpu_cores':4,'teacher_seconds':600,'teacher_requests':24,'max_new_attempts_per_condition':1,
        'human_package_states':['supplemental office','primary bedroom'],'never_select_best_of_retries':True})
    jobs=[]
    for condition,teacher in [('S1','T0'),('S2','T3'),('S3','FINAL_V2')]:
        jid=f'pilot-guidance-{label}-{condition}';prompt=ROOT/'prompts/pilot'/(jid+'.txt');extra=addition(teacher)
        prompt.write_text(TEACHER+('\nFrozen Teacher instructions:\n'+extra if extra else ''))
        config=ROOT/'configs/sessions'/(jid+'.json');write(config,{'role':'teacher','condition':condition,'teacher_version':teacher,'tools':['Bash','Read','Write','Edit','Glob','Grep'],
            'hint_enabled':False,'persistent_capability_enabled':False,'initial_images':[{'path':'/app/reference.png','label':'Reference image'},{'path':'/app/initial.png','label':'Actual current Student reconstruction'}]})
        jobs.append({'id':jid,'condition':condition,'case':label,'mode':'guidance','split':'pilot_blind_supplement','teacher_version':teacher,
            'directory':str(ROOT/'pilot/guidance'/jid),'image':row['reference'],'seed':row['seed'],'prompt':str(prompt),'session_config':str(config),'seconds':600,'calls':24})
    write(ROOT/'configs/jobs/pilot_supplement_guidance.json',jobs)
    print('Predeclared one alternate real office starting state; four actual Student runs, no outcome selection.')

def students():
    row=read(ROOT/'configs/pilot_blind_supplement_initial_states.json')[0];jobs=[]
    for condition in ['S0','S1','S2','S3']:
        jid=f'pilot-student-{row["id"]}-{condition}';seed=ROOT/'pilot/student_seeds'/jid;assert not seed.exists();shutil.copytree(row['seed'],seed)
        explanation='No teacher guidance is provided.'
        if condition!='S0':
            job=next(x for x in read(ROOT/'configs/jobs/pilot_supplement_guidance.json') if x['condition']==condition)
            path=selected(job)/'workspace/teacher_hint.md';assert path.exists(),'Do not invent missing guidance.'
            shutil.copyfile(path,seed/'teacher_hint.md');explanation='The following is the actual Teacher guidance, also saved in /app/teacher_hint.md. Assess it using the actual reference and reconstruction; you decide what changes to make.\n\n'+path.read_text()
        prompt=ROOT/'prompts/pilot'/(jid+'.txt');prompt.write_text(STUDENT.replace('__GUIDANCE__',explanation));config=ROOT/'configs/sessions'/(jid+'.json')
        write(config,{'role':'student','condition':condition,'tools':['Bash','Read','Write','Edit','Glob','Grep'],'hint_enabled':condition!='S0','persistent_capability_enabled':False,
            'initial_images':[{'path':'/app/reference.png','label':'Reference image'},{'path':'/app/initial.png','label':'Starting reconstruction'}]})
        jobs.append({'id':jid,'condition':condition,'case':row['id'],'mode':'student','split':'pilot_blind_supplement','directory':str(ROOT/'pilot/students'/jid),
            'image':row['reference'],'seed':str(seed),'prompt':str(prompt),'session_config':str(config),'seconds':900,'calls':64})
    write(ROOT/'configs/jobs/pilot_supplement_students.json',jobs);print('Prepared four supplemental Students with actual guidance, same budgets.')

if __name__=='__main__':
    import sys
    students() if len(sys.argv)>1 and sys.argv[1]=='students' else main()
