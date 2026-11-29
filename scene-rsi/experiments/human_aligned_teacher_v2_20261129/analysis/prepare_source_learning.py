"""Three development-only information conditions, with the same genuine feedback."""
import json
from pathlib import Path
import shutil
from reviews import find_review

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'scene-human-alignment'


def main():
    cases=json.loads((ROOT/'configs/development_cases.json').read_text())
    required=[find_review('T0',c['id'])[0] for c in cases]
    assert all(p is not None for p in required),'Wait for all10 T0 development outputs, including documented technical retries if necessary.'
    first=json.loads((ROOT/'data/originals/batch01.json').read_text())['annotations']
    second=json.loads((ROOT/'private/development_annotations.json').read_text())
    descriptions={
        'A_R1':'GT-only learning source: actual reference/candidate images and real human development feedback. No Student code, editable states or trajectory files supplied.',
        'B_R1':'Trajectory-only learning source: real second-batch Student images/actions/results/code/editable states plus the same22 real human development annotations. No target reference image pixels supplied. The first12 controlled-GT cases have neither Student trajectories nor Student images, so their feedback and T0 text remain available but their controlled-GT images are not supplied. Human reasons, Student code and T0 descriptions may indirectly reveal target information; this is not completely target-information-free.',
        'C_R1':'GT+Trajectory learning source: actual reference/candidate images, Student evidence, and the same real human development feedback.'}
    records=[]
    for ident,annotation in first.items():
        records.append({'id':ident,'batch':1,'kind':'comparison','split':'development','human_original':annotation,
            'original_T0':json.loads((OLD/'runs'/f'T0-{ident}'/'workspace/pair_review.json').read_text()),
            'images':{'reference':f'/app/images/{ident}/reference.png','A':f'/app/images/{ident}/A.png','B':f'/app/images/{ident}/B.png'},'trajectory_available':False})
    for case in cases:
        ident=case['id'];record={'id':ident,'batch':2,'kind':case['kind'],'split':'development',
            'human_original':second[ident+'-F'],'blind_preference_source':case['blind_label_source'],
            'original_T0':find_review('T0',ident)[0],
            'images':{'reference':f'/app/images/{ident}/reference.png','A':f'/app/images/{ident}/A.png'},'trajectory_available':True}
        if case['kind']!='single':record['images']['B']=f'/app/images/{ident}/B.png'
        records.append(record)
    jobs=[]
    contract='''Your output teacher.md is appended to the fixed task instruction, not a replacement for its schema. Pairwise modes supply reference,A,B and request preference/strength/confidence/reason/observations/next_priority/uncertainties; single modes supply reference,A and require preference:null. Order-aware progress modes are fresh sessions separate from blind preference. Mechanism probes ask observed scene_changed and camera_changed true/false/unknown, with evidence and uncertainty. Core source comparisons use identical image-only Read/Write permissions. Additional code/state/tool inference is reported separately. The same Student budget and starting state will later be used to investigate actual guidance, without test human answers.'''
    for condition,description in descriptions.items():
        seed=ROOT/'learning/seeds'/condition;assert not seed.exists(),'Preserve learning inputs.'
        seed.mkdir(parents=True)
        selected=json.loads(json.dumps(records))
        for record in selected:
            ident=record['id'];source=(OLD/'data/blind_inputs'/ident) if record['batch']==1 else ROOT/'data/blind_images'/ident
            folder=seed/'images'/ident;folder.mkdir(parents=True)
            if condition=='B_R1' and record['batch']==1:
                record['images']={}
                record['image_availability']='No Student image/trajectory for these controlled-GT cases; feedback and T0 text only.'
                continue
            for p in source.glob('*.png'):
                if condition=='B_R1' and p.name=='reference.png':continue
                shutil.copyfile(p,folder/p.name)
            if condition=='B_R1':record['images'].pop('reference',None)
        if condition in ['B_R1','C_R1']:shutil.copytree(ROOT/'data/development_trajectory',seed/'trajectory')
        (seed/'learning_input.json').write_text(json.dumps({'scope':'22 real development fidelity annotations from one user; no independent or formal plausibility labels.',
            'condition':condition,'records':selected,'matching_truth':'Semantic/model interpretations are provisional; original human fields remain authoritative but non-exhaustive.'},ensure_ascii=False,indent=2))
        (seed/'information_condition.txt').write_text(description)
        (seed/'inference_contract.txt').write_text(contract)
        prompt=ROOT/'prompts'/f'learner-{condition}.txt';prompt.write_text((ROOT/'prompts/teacher_learner.txt').read_text().replace('__CONDITION__',description))
        config=ROOT/'configs/sessions'/f'learner-{condition}.json'
        config.write_text(json.dumps({'role':'teacher_learner','condition':condition,'tools':['Bash','Read','Write','Edit','Glob','Grep'],'initial_images':[],
            'primary_image_name':'bootstrap_student_render.png','hint_enabled':False,'persistent_capability_enabled':False},indent=2))
        jobs.append({'id':'learner-'+condition,'condition':condition,'directory':str(ROOT/'learning/runs'/condition),
            'image':str(ROOT/'data/blind_images/Q001/A.png'),'seed':str(seed),'prompt':str(prompt),'session_config':str(config),'seconds':1200,'calls':48})
    path=ROOT/'configs/jobs/source_learning.json';path.write_text(json.dumps(jobs,indent=2))
    print('Prepared3 equal-budget source learners on22 actual development annotations.')


if __name__=='__main__':main()
