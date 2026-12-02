"""Uninstalled sidecar adapter for the inspected run_rsi evaluation job contract."""
from pathlib import Path
from . import evaluate
from .tools import load,write

def payload_from_job(job):
    run=Path(job['student_run']).resolve();record=load(run/'run.json',{});state=load(run/'status.json',{})
    if state.get('status') in ['starting','running'] or record.get('status') in ['prepared','started']:raise ValueError('Only ended Student runs can be replayed')
    reference=Path(job['reference_image']).resolve() if job.get('reference_image') else next((p for p in [run/'inputs/reference.png',run/'workspace/reference.png'] if p.is_file()),None)
    return {'run_id':record.get('run_id',job.get('job_id',run.name)),'reference_image':str(reference) if reference else None,
        'student_blend':str(run/'workspace/scene.blend'),'optional_student_render':str(run/'workspace/final.png') if (run/'workspace/final.png').is_file() else None}

def evaluate_job(job,capability_library,output_dir,config=None,offline_replay=False):
    cfg=load(config) if isinstance(config,(str,Path)) else config or {}
    if not cfg.get('integration',{}).get('enabled',False) and not offline_replay:
        return {'status':'disabled','pipeline_enabled':False,'human_aligned_feedback':None,'downstream_decisions_updated':False}
    payload=payload_from_job(job)
    if payload['reference_image'] is None:raise FileNotFoundError('Pipeline job has no actual reference image')
    feedback=evaluate(payload['reference_image'],payload['student_blend'],capability_library,output_dir,cfg,payload['optional_student_render'])
    result={'run_id':payload['run_id'],'status':feedback['status'],'pipeline_enabled':False,'offline_replay':offline_replay,
        'human_aligned_feedback':feedback,'evidence_index':str(Path(output_dir).resolve()/'evidence_index.json'),
        'run_summary':str(Path(output_dir).resolve()/'run_summary.json'),'downstream_decisions_updated':False,
        'score_mapping':None,'preference_mapping':None,'promotion_signal':None}
    write(Path(output_dir)/'adapter_result.json',result);return result
