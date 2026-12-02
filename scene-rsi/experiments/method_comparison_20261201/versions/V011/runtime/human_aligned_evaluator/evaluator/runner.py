"""Standalone F(I_ref, Student, J, T) over the original SDK supervisor."""
import json
from pathlib import Path
import shutil
import subprocess
import time
from .environment import ROOT,PYTHON,baseline_tool
from .schema import SCHEMA,VERSION,validate,empty,delivery_evidence
from .tools import load,write

def lines(path):return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()] if Path(path).exists() else []

def model_library_view(snapshot, visible, blind):
    """Keep the original snapshot and hide identifying metadata from the model."""
    if not blind:
        return snapshot
    shutil.copytree(snapshot, visible)
    write(visible / 'manifest.json', {'capability_version': 'evaluation-capability', 'status': 'fixed'})
    return visible


def model_identifiers(cfg,evaluation_id,manifest):
    if cfg.get('blind_capability_version'):
        return 'evaluation','evaluation-capability','fixed'
    return evaluation_id,manifest['capability_version'],manifest['status']

def coverage_issues(records,evidence,trusted_records):
    issues=[]
    unsuccessful=[r['id']+' ('+r['status']+')' for r in records if r['status']!='ok']
    if unsuccessful:issues.append('Inspection tools did not all complete: '+', '.join(unsuccessful))
    if not trusted_records:issues.append('Trusted inspection record unavailable; tool results cannot be independently confirmed')
    if not all(next((e.get('image_delivered',False) for e in evidence if e['id']==i),False) for i in ['REF','BASE']):
        issues.append('Initial reference or baseline image not found in an answered model request')
    if not any(e.get('kind')=='inspect_scene' and e.get('status')=='ok' and e.get('delivered') for e in evidence) or not any(e.get('diagnostic_image') and e.get('status')=='ok' and e.get('image_delivered') for e in evidence):
        issues.append('Model-visible inspection/diagnostic image coverage incomplete')
    return issues

def evaluate(reference_image,student_blend,capability_library,output_dir,config=None,optional_student_render=None):
    out=Path(output_dir).resolve();ref=Path(reference_image).resolve();student=Path(student_blend).resolve();library=Path(capability_library).resolve()
    if out==library or library in out.parents or out==student.parent or student.parent in out.parents:raise ValueError('Output must be outside input library and Student directory')
    if out.exists() and any(out.iterdir()):raise FileExistsError('Use a new empty output directory; all failed attempts are retained')
    out.mkdir(parents=True,exist_ok=True);started=time.time();evaluation_id=out.name
    cfg=load(ROOT/'configs/default.json');cfg.update(load(config) if isinstance(config,(str,Path)) else config or {})
    manifest=None;feedback=None;problems=[];state={};evidence=[];known_objects=set();input_check={};failure=None;trusted_records=False
    session=out/'runtime';workspace=session/'workspace';workspace.mkdir(parents=True)
    summary={'evaluation_id':evaluation_id,'evaluator_version':'0.1.0','model':cfg['model'],'reasoning_effort':cfg['reasoning_effort'],
        'agent_loop':'Claude Agent SDK','model_backend':'Original Codex CLI Bridge','started_at':started,'budget':cfg,'pipeline_enabled':cfg.get('integration',{}).get('enabled',False),
        'input_scope':['reference image','current Student blend','optional current Student render','frozen generic J'],
        'forbidden_inputs_mounted':False,'student_source_provided':False,'input_scene_saved':False,'human_alignment_validation':'provisional'}
    try:
        if cfg['model']!='gpt-6.1-terra' or cfg['reasoning_effort']!='low':raise ValueError('Only verified gpt-6.1-terra/low is configured; no silent substitution')
        if not 1<=cfg['model_calls']<=12 or not 0<=cfg['max_extra_views']<=4 or cfg['threads']!=4:raise ValueError('Exceeds fixed model/view/4-thread budget')
        if cfg['seconds']<=0:raise TimeoutError('Evaluation budget expired before startup')
        for path in [ref,student,library/'manifest.json']:
            if not path.is_file():raise FileNotFoundError(str(path))
        manifest=load(library/'manifest.json');entries=manifest['entries']
        model_evaluation_id,model_capability_version,model_capability_status=model_identifiers(cfg,evaluation_id,manifest)
        for name in entries:
            p=(library/name).resolve()
            if library not in p.parents or not p.is_file():raise ValueError('Invalid capability entry '+name)
        allowed=out/'inputs';jcopy=allowed/'J';scopy=allowed/'student';scopy.mkdir(parents=True)
        shutil.copytree(library,jcopy);shutil.copy2(student,scopy/'student.blend');shutil.copy2(ref,allowed/('reference'+ref.suffix))
        jvisible=model_library_view(jcopy,allowed/'J-visible',cfg.get('blind_capability_version',False))
        # Only explicit current-Student resource files may accompany the scene.
        for resource in cfg.get('student_resources',[]):
            source=Path(resource['source']).resolve();relative=Path(resource['relative_path'])
            if relative.is_absolute() or '..' in relative.parts:raise ValueError('Resource path must be relative')
            target=scopy/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
        ctx={'workspace':'/app','student_blend':'/student/student.blend','blender':'/opt/blender/blender','max_extra_views':cfg['max_extra_views'],
            'render_max_dimension':cfg['render_max_dimension'],'tool_timeout_seconds':cfg['tool_timeout_seconds'],'deadline':started+cfg['seconds']}
        if optional_student_render:
            image=Path(optional_student_render).resolve()
            if not image.is_file():raise FileNotFoundError(str(image))
            baseline=workspace/'evidence/BASE'/('render'+image.suffix);baseline.parent.mkdir(parents=True);shutil.copy2(image,baseline)
        else:
            result=baseline_tool(workspace,scopy,'render_view',{'view':'original'},dict(ctx,baseline=True),cfg['cpu_affinity'])
            if result['status']!='ok':raise RuntimeError('Baseline render failed: '+str(result['result']))
            baseline=workspace/Path(result['image_path']).relative_to('/app')
        refcopy=workspace/'evidence/REF'/('reference'+ref.suffix);refcopy.parent.mkdir(parents=True);shutil.copy2(ref,refcopy)
        evidence=[{'id':'REF','kind':'reference_image','files':[str(refcopy.relative_to(workspace))],'diagnostic_image':False},
                  {'id':'BASE','kind':'current_student_baseline','files':[str(baseline.relative_to(workspace))],'diagnostic_image':False,'provided_optional_render':bool(optional_student_render)}]
        prompt=f'''Evaluate one current Student scene against the reference. You are a fixed evaluator, not a Student repair agent or an RSI learner. No target 3D GT, human answers or historical evaluations are available. Do not request them. Do not modify the scene or J.

Frozen J ({model_capability_version}; {model_capability_status}) is actually loaded below. Reference image evidence ID is REF. Current normal-view image evidence ID is BASE. The immutable Student is /student/student.blend. All inspections use fixed SDK tools. Generated render tool results include real image content; inspect it before claiming its appearance. You may use Read on a returned image again. No Bash or arbitrary code execution tool is enabled.

Obtain inspect_scene; use filters if its object list is truncated. Then choose useful object/material/relation and rendering checks yourself. Use a supplementary diagnostic view to investigate at least one concrete uncertainty in this tool-enhanced assessment; the target and view are your choice. There are at most {cfg['max_extra_views']} extra views. Do not call all tools merely to fill a checklist. Never count Blender Objects as semantic furniture without evidence. Tools preserve actual Student materials, lights, color settings and engine; disclose inspection camera/isolation changes.

Separate main_view, inspection_view and technical_only. Purely technical facts belong in technical_findings, not automatically the major visual problems. State concrete evidence, uncertainty and whether proposed causes are hypotheses or verified. Use only actual stable object IDs (or [] if identity unresolved) and real evidence IDs returned by tools. No A/B selection, total quality score or fixed defect count. Priorities are your suggestions, not human labels.

Write /app/feedback.json using exactly the supplied schema. Deliver actual files, then end. Budget: {cfg['model_calls']} model requests, {cfg['seconds']} seconds; finish the report before exhausting it. Tools can be requested together when useful and execute serially for Blender.

JSON schema:
{json.dumps(SCHEMA,ensure_ascii=False)}
Use evaluation_id={model_evaluation_id}, evaluator_version=0.1.0, capability_version={model_capability_version}, schema_version={VERSION}. Execution status does not judge scene quality. If observation is incomplete use partial and explain coverage.
'''
        for index,name in enumerate(entries,1):
            label='entry '+(str(index) if cfg.get('blind_capability_version') else name)
            prompt+='\nFrozen capability '+label+':\n'+(jcopy/name).read_text()+'\n'
        config_session={'role':'human_aligned_evaluator','tools':['Read','Write'],'hint_enabled':False,'persistent_capability_enabled':True,
            'system_prompt':'You are a fixed, read-only scene evaluator using the supplied frozen capability library and fixed inspection tools. Only write evaluation outputs. Never edit a Student scene, query hidden target assets or update capabilities. Follow the actual evidence and output contract.',
            'initial_images':[{'path':'/app/'+str(refcopy.relative_to(workspace)),'label':'Reference image (REF)'},{'path':'/app/'+str(baseline.relative_to(workspace)),'label':'Current Student normal-view baseline (BASE)'}],
            'readonly_mounts':[{'source':str(scopy),'target':'/student'},{'source':str(jvisible),'target':'/J'},{'source':str(ROOT/'evaluator'),'target':'/evaluator'}]}
        (session/'inputs').mkdir(exist_ok=True);write(session/'inputs/evaluator_context.json',ctx);write(out/'session_config.json',config_session);(out/'prompt.txt').write_text(prompt)
        remaining=max(1,int(started+cfg['seconds']-time.time()))
        argv=[PYTHON,str(ROOT/'runtime_source/harness/run_sdk_session.py'),'--directory',str(session),'--image',str(ref),'--prompt',str(out/'prompt.txt'),
            '--seconds',str(remaining),'--calls',str(cfg['model_calls']),'--cpus',','.join(map(str,cfg['cpu_affinity'])),'--port',str(cfg['port']),'--session-config',str(out/'session_config.json')]
        write(out/'invocation.json',{'argv':argv})
        with (out/'supervisor.log').open('wb') as log:proc=subprocess.run(argv,stdout=log,stderr=subprocess.STDOUT)
        state=load(session/'status.json',{})
        if proc.returncode:problems.append('SDK supervisor exited '+str(proc.returncode))
        trusted_path=session/'capture/trusted_tool_trace.jsonl'
        trusted_records=state.get('status')=='completed' and proc.returncode==0 and trusted_path.is_file()
        records=lines(trusted_path if trusted_records else workspace/'tool_trace.jsonl')
        for record in records:
            evidence.append({'id':record['id'],'kind':record['operation'],'files':record['files'],'diagnostic_image':record['diagnostic_image'],'status':record['status'],'result':record['result']})
            if record['operation']=='inspect_scene' and record['status']=='ok':
                known_objects.update('O'+str(i).zfill(4) for i in range(1,record['result']['total_objects']+1))
                known_objects.update('I'+str(i).zfill(4) for i in range(1,record['result']['total_instances']+1))
        request=lines(session/'bridge/model_requests.jsonl');responses=lines(session/'bridge/model_responses.jsonl')
        delivery_evidence(request,responses,evidence,workspace)
        if not trusted_records:
            for item in evidence:
                if item['id'] not in ('REF','BASE'):item['delivered']=False
        try:feedback=load(workspace/'feedback.json')
        except (ValueError,OSError) as error:problems.append('Invalid feedback JSON: '+str(error))
        if feedback is None:problems.append('No actual feedback artifact delivered')
        else:
            problems+=validate(feedback,evidence,workspace,known_objects)
            if feedback.get('capability_version')!=model_capability_version:problems.append('Evaluator reported a different capability version')
            if feedback.get('evaluation_id')!=model_evaluation_id:problems.append('Evaluator reported a different evaluation ID')
            if cfg.get('blind_capability_version'):
                feedback['capability_version']=manifest['capability_version'];feedback['evaluation_id']=evaluation_id
        if problems:feedback=empty(evaluation_id,manifest['capability_version'],'failed','; '.join(problems))
        elif state.get('status')!='completed':
            feedback['status']='partial';feedback['uncertainties'].append('SDK execution incomplete; see actual stop reason')
        if feedback['status']!='failed':
            issues=coverage_issues(records,evidence,trusted_records)
            if issues:
                feedback['status']='partial';feedback['uncertainties'].extend(issues)
        input_check={'student_original_equals_readonly_snapshot':student.read_bytes()==(scopy/'student.blend').read_bytes(),
            'capability_original_equals_snapshot':all((library/p.relative_to(jcopy)).read_bytes()==p.read_bytes() for p in jcopy.rglob('*') if p.is_file())}
        if not all(input_check.values()):
            feedback['status']='failed';feedback['uncertainties'].append('An original input changed relative to its read-only snapshot')
    except Exception as error:
        failure=type(error).__name__+': '+str(error);problems.append(failure)
        feedback=empty(evaluation_id,(manifest or {}).get('capability_version','unavailable'),'failed',failure)
    finally:
        if (workspace/'evidence').exists():shutil.copytree(workspace/'evidence',out/'evidence',dirs_exist_ok=True)
        trusted_path=session/'capture/trusted_tool_trace.jsonl'
        records=lines(trusted_path if trusted_records else workspace/'tool_trace.jsonl')
        if not evidence:
            evidence=[{'id':r['id'],'kind':r['operation'],'files':r['files'],'diagnostic_image':r['diagnostic_image'],'status':r['status']} for r in records]
        if (workspace/'tool_trace.jsonl').exists():shutil.copy2(workspace/'tool_trace.jsonl',out/'tool_trace.jsonl')
        else:(out/'tool_trace.jsonl').write_text('')
        request=lines(session/'bridge/model_requests.jsonl');responses=lines(session/'bridge/model_responses.jsonl');usage=lines(session/'bridge/token_usage.jsonl')
        total={key:sum(x.get('usage',{}).get(key,0) for x in usage) for key in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens']}
        summary.update(status=feedback['status'],capability_version=(manifest or {}).get('capability_version'),capability_status=(manifest or {}).get('status'),
            finished_at=time.time(),elapsed_seconds=time.time()-started,model_requests=len(request),model_responses=len(responses),known_token_usage=total,
            usage_missing_requests=max(0,len(request)-len(usage)),usage_is_lower_bound=len(usage)<len(request),currency_cost=None,
            trusted_tool_records=trusted_records,tool_calls=len(records),diagnostic_views=sum(r['diagnostic_image'] for r in records),baseline_views=sum(r.get('baseline',False) for r in records),
            input_preservation=input_check,validation_errors=problems,supervisor_state=state,
            known_limitations=['J remains provisional/development-derived; engineering acceptance is not human-alignment validation.',
                'Single-image hidden target geometry and absolute target dimensions unknown. Bounding measurements are approximate where stated.',
                'External resources not explicitly supplied or packed remain unavailable; no historical directory is mounted.'])
        write(out/'feedback.json',feedback);write(out/'evidence_index.json',evidence);write(out/'run_summary.json',summary)
        report='# Evaluation '+evaluation_id+'\n\nExecution: '+feedback['status']+'; J: '+str(summary['capability_version'])+' (provisional). No overall aesthetic score.\n\n'
        for key in ['main_defects','additional_observations','technical_findings']:
            report+='## '+key+'\n\n'
            for d in feedback[key]:report+=f"- {d['id']}: {d['problem']}\n  Scope: {d['visibility_scope']}; severity: {d['severity']}; suggested priority: {d['priority']}; confidence: {d['confidence']}. Evidence: {', '.join(d['evidence_ids'])}. {d['uncertainty']}\n"
        report+='\n## Uncertainties\n\n'+'\n'.join('- '+s for s in feedback['uncertainties'])+'\n\nAn empty defects list after failed/incomplete inspection does not mean the scene has no problems.\n'
        (out/'report.md').write_text(report)
    return feedback
