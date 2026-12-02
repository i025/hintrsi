"""Staged two-condition pilot using the existing RSI controller.

The plan and all results are private paths supplied by the caller. Each phase
runs in its own process; a failed or interrupted phase is retained and never
silently retried. This entry point performs no model work on import or prepare.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import shutil
import sys
import time

import run_rsi
from run_capability_acquisition import write
from rsi_evidence import read

ORDER=('U1','H1','U2','H2')


def paths(plan):
    return {name:Path(plan['studies'][name]) for name in ('B','U','H')}


def prepare(plan_file):
    plan=read(plan_file); state=Path(plan['state_file'])
    if state.exists():raise FileExistsError('Pilot has already been prepared')
    started=[]
    try:
        for name in ('B','U','H'):
            run_rsi.prepare(plan['configurations'][name]);started.append(name)
    finally:
        write(state,{'status':'prepared' if len(started)==3 else 'prepare_incomplete',
                     'prepared_conditions':started,'next_phase':'U1','completed':[],
                     'migration':{},'created_at':time.time()})


def phase(plan_file,name):
    plan=read(plan_file);state_file=Path(plan['state_file']);state=read(state_file)
    if name not in ORDER or state['status'] not in ('prepared','running') or state['next_phase']!=name:
        raise ValueError('Phase does not match the frozen sequence or pilot is stopped')
    condition,number=name[0],int(name[1]);directory=paths(plan)[condition]
    controller=run_rsi.Controller(directory)
    if len(controller.record['rounds'])!=number-1:
        raise ValueError('Prior actual round missing or attempt already exists')
    os.environ['SCENE_RSI_GLOBAL_BUDGET']=plan['global_budget']
    os.environ['SCENE_RSI_BUDGET_CONDITION']=condition
    os.environ['SCENE_RSI_BUDGET_PURPOSE']='development'
    state.update(status='running',active_phase=name);write(state_file,state)
    controller.record['status']='started';controller.save()
    previous={x:signal.getsignal(x) for x in (signal.SIGTERM,signal.SIGINT)}
    def stop(signum,frame):raise SystemExit(128+signum)
    for value in previous:signal.signal(value,stop)
    try:
        controller.monitor();controller.round(number)
        row=controller.record['rounds'][-1]
        if row['status']!='completed':raise RuntimeError('Round ended '+str(row['status']))
        state['completed'].append(name)
        state['next_phase']=ORDER[len(state['completed'])] if len(state['completed'])<len(ORDER) else None
        state['status']='rounds_completed' if state['next_phase'] is None else 'running'
    except BaseException as error:
        state.update(status='stopped',error={'phase':name,'type':type(error).__name__,'message':str(error)})
        controller.record.update(status='stopped',error=state['error']);controller.save()
        raise
    finally:
        state.pop('active_phase',None);write(state_file,state)
        for value,handler in previous.items():signal.signal(value,handler)


def resume_states(plan_file, name):
    """Resume only the recorded pre-Alignment failure; retain its originals."""
    plan=read(plan_file);state_file=Path(plan['state_file']);state=read(state_file)
    error=state.get('error') or {}
    if (name not in ORDER or state['status']!='stopped' or state['next_phase']!=name
            or error.get('phase')!=name or error.get('type')!='AttributeError'
            or error.get('message')!="'str' object has no attribute 'get'"):
        raise ValueError('This recovery is limited to the recorded States evidence-format failure')
    condition,number=name[0],int(name[1]);directory=paths(plan)[condition]
    controller=run_rsi.Controller(directory);root=directory/'rounds'/('R'+str(number).zfill(3))
    if len(controller.record['rounds'])!=number:
        raise ValueError('The failed round is not the last actual round')
    archive=root/'recovery_before_states_resume'
    archive.mkdir()
    for source,label in [(state_file,'run_state.json'),(directory/'study.json','study.json'),
                         (root/'round.json','round.json'),(root/'experience_index.json','experience_index.json'),
                         (root/'source_selection.json','source_selection.json')]:
        if source.is_file():shutil.copy2(source,archive/label)
    source_dir=archive/'recovery_source';source_dir.mkdir()
    for filename in ['run_pilot.py','run_rsi.py','contrast_evidence.py']:
        shutil.copy2(Path(__file__).parent/filename,source_dir/filename)
    os.environ['SCENE_RSI_GLOBAL_BUDGET']=plan['global_budget']
    os.environ['SCENE_RSI_BUDGET_CONDITION']=condition
    os.environ['SCENE_RSI_BUDGET_PURPOSE']='development'
    state.update(status='running',active_phase=name,recovery_from='saved_states');write(state_file,state)
    controller.record['status']='started';controller.record.pop('error',None);controller.save()
    previous={x:signal.getsignal(x) for x in (signal.SIGTERM,signal.SIGINT)}
    def stop(signum,frame):raise SystemExit(128+signum)
    for value in previous:signal.signal(value,stop)
    try:
        controller.monitor();controller.round(number,resume_states=True)
        if controller.record['rounds'][-1]['status']!='completed':raise RuntimeError('Recovered round did not finish')
        state['completed'].append(name)
        state['next_phase']=ORDER[len(state['completed'])] if len(state['completed'])<len(ORDER) else None
        state['status']='rounds_completed' if state['next_phase'] is None else 'running'
        state.pop('error',None)
    except BaseException as error:
        state.update(status='stopped',error={'phase':name,'type':type(error).__name__,'message':str(error)})
        controller.record.update(status='stopped',error=state['error']);controller.save()
        raise
    finally:
        state.pop('active_phase',None);write(state_file,state)
        for value,handler in previous.items():signal.signal(value,handler)


def freeze(plan_file):
    plan=read(plan_file);state_file=Path(plan['state_file']);state=read(state_file)
    if state['status']!='rounds_completed' or tuple(state['completed'])!=ORDER:
        raise ValueError('All four rounds must finish before freezing and opening migration')
    versions={}
    for condition,directory in paths(plan).items():
        controller=run_rsi.Controller(directory)
        controller.record['status']='completed';controller.record['frozen_library']=controller.record['current_library']
        data={'library':controller.record['frozen_library'],'last_version':controller.record['versions'][-1],
              'selection_protocol':controller.config['selection_protocol'],'final_test_opened':False}
        write(directory/'frozen_version.json',data);controller.save();versions[condition]=data
    write(Path(plan['state_file']).parent/'frozen_versions.json',versions)
    from global_budget import GlobalBudget
    GlobalBudget(plan['global_budget']).advance_to_validation()
    state['status']='frozen';state['frozen_at']=time.time();write(state_file,state)


def migrate(plan_file,condition):
    plan=read(plan_file);state_file=Path(plan['state_file']);state=read(state_file)
    if state['status']!='frozen' or condition not in paths(plan) or condition in state['migration']:
        raise ValueError('Freeze all versions first; never silently rerun migration')
    directory=paths(plan)[condition];config_file=directory/'configuration.json';config=read(config_file)
    config['tasks']['final']=plan['migration_tasks'];config['limits']['final_repeats']=2;write(config_file,config)
    os.environ['SCENE_RSI_GLOBAL_BUDGET']=plan['global_budget']
    os.environ['SCENE_RSI_BUDGET_CONDITION']=condition
    os.environ['SCENE_RSI_BUDGET_PURPOSE']='validation_migration'
    controller=run_rsi.Controller(directory)
    state['migration'][condition]={'status':'started'};write(state_file,state)
    try:
        controller.final_test();state['migration'][condition]={'status':'ended'}
    except BaseException as error:
        state['migration'][condition]={'status':'stopped','error':type(error).__name__+': '+str(error)}
        raise
    finally:write(state_file,state)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['prepare','phase','resume-states','freeze','migrate'])
    parser.add_argument('--plan',required=True,type=Path);parser.add_argument('--name')
    args=parser.parse_args()
    if args.stage=='prepare':prepare(args.plan)
    elif args.stage=='phase':phase(args.plan,args.name)
    elif args.stage=='resume-states':resume_states(args.plan,args.name)
    elif args.stage=='freeze':freeze(args.plan)
    else:migrate(args.plan,args.name)

if __name__=='__main__':main()
