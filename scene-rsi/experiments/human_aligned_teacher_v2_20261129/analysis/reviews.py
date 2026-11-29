"""Read actual artifacts; select at most one documented technical retry."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'scene-human-alignment'

def read(path,default=None):
    path=Path(path)
    return json.loads(path.read_text()) if path.exists() else default

def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2))

def output_name(job):
    return {'progress':'progress_review.json','mechanism':'mechanism_review.json','semantic':'semantic_review.json','guidance':'guidance_review.json'}.get(job['mode'],'pair_review.json')

def artifact(directory,name):
    path=Path(directory)/'workspace'/name
    if name=='guidance_review.json' and not (Path(directory)/'workspace/teacher_hint.md').exists():return None
    try:return json.loads(path.read_text())
    except (OSError,ValueError):
        if name=='semantic_review.json':return read(Path(directory)/'workspace/semantic_review.normalized.json')
        return None

def semantic_review_path(directory):
    path=Path(directory)/'workspace/semantic_review.json'
    try:json.loads(path.read_text());return path
    except (OSError,ValueError):
        normalized=path.with_name('semantic_review.normalized.json')
        return normalized if normalized.exists() else path

def selected(job):
    original=Path(job['directory']);name=output_name(job)
    if artifact(original,name) is not None:return original
    retry=original.with_name(original.name+'-technical-retry-1')
    return retry if artifact(retry,name) is not None else original

def jobs_for(list_name):return read(ROOT/'configs/jobs'/(list_name+'.json'),[])

def pilot_initials():
    return read(ROOT/'configs/all_pilot_initial_states.json') or read(ROOT/'configs/pilot_initial_states.json')

def find_review(condition,ident,mode='blind',split='development'):
    for path in sorted((ROOT/'configs/jobs').glob('*.json')):
        for job in read(path,[]):
            if job.get('condition')==condition and job.get('case')==ident and job.get('mode')==mode and job.get('split')==split and not job.get('technical_retry'):
                directory=selected(job)
                result=artifact(directory,output_name(job))
                if result is not None:return result,str(directory)
    return None,None

def addition(condition):
    if condition=='T0':return ''
    if condition=='T1':return (OLD/'prompts/T1.txt').read_text().split('Existing provisional human principle (predates the current annotation batch):\n',1)[1]
    if condition in ['T2','T3']:return (OLD/'knowledge'/(condition+'_V1.md')).read_text()
    return Path(read(ROOT/'configs/candidates'/(condition+'.json'))['instruction_path']).read_text()

def regression(condition):
    labels=read(ROOT/'data/originals/batch01.json')['annotations'];rows=[]
    for ident,human in labels.items():
        if condition in ['T0','T1','T2','T3']:
            directory=OLD/'runs'/(condition+'-'+ident)
            result=artifact(directory,'pair_review.json');source=str(directory)
        else:result,source=find_review(condition,ident,split='regression')
        rows.append({'id':ident,'human':human.get('preference'),'prediction':result.get('preference') if result else None,
                     'available':result is not None,'correct':result.get('preference')==human.get('preference') if result else None,'source':source})
    return rows

def score(condition,split='development'):
    cases=read(ROOT/'configs'/('development_cases.json' if split=='development' else 'independent_case_inputs.json'))
    labels=read(ROOT/'private'/('development_annotations.json' if split=='development' else 'sealed_independent_annotations.json'))
    rows=[]
    for case in cases:
        human=labels[case['id']+'-F'];target=human.get('blind_stage',human).get('preference')
        result,source=find_review(condition,case['id'],split=split)
        rows.append({'id':case['id'],'kind':case['kind'],'human':target if case['kind']!='single' else None,
            'prediction':result.get('preference') if result else None,'available':result is not None,
            'correct':result.get('preference')==target if result and case['kind']!='single' else None,
            'confidence':result.get('confidence') if result else None,'human_confidence':human.get('blind_stage',human).get('confidence'), 'source':source})
    paired=[x for x in rows if x['kind']!='single']
    result={'paired_correct':sum(x['correct'] is True for x in paired),'paired_total':len(paired),'paired_available':sum(x['available'] for x in paired),
        'single_available':sum(x['available'] for x in rows if x['kind']=='single'),'cases':rows}
    for name,predicate in [('directional',lambda x:x['human'] in ['A','B']),('similar',lambda x:x['human']=='similar'),('uncertain',lambda x:x['human']=='uncertain'),('high_confidence',lambda x:x['human_confidence']=='high')]:
        sub=[x for x in paired if predicate(x)];result[name]={'correct':sum(x['correct'] is True for x in sub),'total':len(sub),'available':sum(x['available'] for x in sub)}
    if split=='development':
        reg=regression(condition);result['regression']={'correct':sum(x['correct'] is True for x in reg),'total':len(reg),'available':sum(x['available'] for x in reg),'cases':reg}
    else:return result  # Development mechanism probes are not independent human holdout outcomes.
    truth=read(ROOT/'private/mechanism_truth.json',[]);probes=[]
    for case in truth:
        prediction,source=find_review(condition,case['id'],'mechanism','mechanism')
        probes.append({'id':case['id'],'purpose':case['purpose'],'available':prediction is not None,'scene_answered':prediction is not None and type(prediction.get('scene_changed')) is bool,
            'scene_correct':prediction is not None and type(prediction.get('scene_changed')) is bool and prediction['scene_changed']==case['scene_changed'],
            'camera_correct':prediction is not None and type(prediction.get('camera_changed')) is bool and prediction['camera_changed']==case['camera_changed'],'source':source})
    result['mechanisms']={}
    for purpose in ['development','check']:
        subset=[x for x in probes if x['purpose']==purpose]
        result['mechanisms'][purpose]={'scene_correct':sum(x['scene_correct'] for x in subset),'scene_answered':sum(x['scene_answered'] for x in subset),'available':sum(x['available'] for x in subset),'total':len(subset),'cases':subset}
    return result
