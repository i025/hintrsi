"""Audit actual SDK/image/tool/feedback chains; never synthesizes model results."""
from collections import Counter
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluator.environment import ROOT
from evaluator.runner import lines
from evaluator.schema import validate
from evaluator.tools import load,write

def strings(value):
    if isinstance(value,str):yield value
    elif isinstance(value,dict):
        for v in value.values():yield from strings(v)
    elif isinstance(value,list):
        for v in value:yield from strings(v)

def audit_case(ident):
    out=ROOT/'acceptance/e2e'/ident;run=out/'runtime';summary=load(out/'run_summary.json',{});feedback=load(out/'feedback.json')
    if feedback is None:return {'id':ident,'passed':False,'blockers':['Missing actual feedback.json']}
    requests=lines(run/'bridge/model_requests.jsonl');responses=lines(run/'bridge/model_responses.jsonl');usage=lines(run/'bridge/token_usage.jsonl')
    response_map={r['request_id']:r for r in responses};call_names={};writes=[]
    for i,req in enumerate(requests):
        response=response_map.get(req['request_id']);calls=response['response']['choices'][0]['message'].get('tool_calls',[]) if response else []
        for c in calls:
            name=c['function']['name'];call_names[c['id']]=name
            if name=='Write':writes.append({'response_index':i,'arguments':json.loads(c['function']['arguments'])})
    records=lines(out/'tool_trace.jsonl');renders=[r for r in records if r['image_path'] and r['diagnostic_image'] and r['status']=='ok']
    chains=[]
    for i,req in enumerate(requests):
        folder=run/'bridge'/req['request_id']
        for image in load(folder/'image_attachments.json',[]):
            for association in image['associations']:
                tool=call_names.get(association.get('tool_call_id'),'')
                if tool not in ['mcp__checks__render_view','mcp__checks__render_closeup']:continue
                p=Path(image['path'])
                match=next((r for r in renders if p.read_bytes()==(out/Path(r['image_path']).relative_to('/app')).read_bytes()),None)
                if not match:continue
                before_write=any(w['response_index']>=i and w['arguments'].get('file_path')=='/app/feedback.json' for w in writes)
                cited=any(match['id'] in d['evidence_ids'] for key in ['main_defects','additional_observations','technical_findings'] for d in feedback[key])
                chains.append({'evidence_id':match['id'],'request_id':req['request_id'],'request_index':i,'attachment_index':image['attachment_index'],
                    'media_type':image['media_type'],'bytes':image['bytes'],'actual_tool_call_id':association.get('tool_call_id'),
                    'actual_sdk_tool':tool,'image_bytes_equal_real_tool_render':True,'successful_model_response':req['request_id'] in response_map,
                    'image_input_before_feedback_write':before_write,'cited_in_actual_feedback':cited})
    first_messages=list(strings(requests[0]['request']['messages'])) if requests else []
    j=load(ROOT/'capabilities/J-0.1/manifest.json');j_loaded=all(any((ROOT/'capabilities/J-0.1'/name).read_text() in s for s in first_messages) for name in j['entries'])
    sdk=load(run/'sdk_command.json',[]);session=load(out/'session_config.json',{});mounts=session.get('readonly_mounts',[])
    read_only_boundary=bool(sdk) and {m['target'] for m in mounts}=={'/student','/J','/evaluator'}
    for m in mounts:
        read_only_boundary=read_only_boundary and any(sdk[i:i+3]==['--ro-bind',m['source'],m['target']] for i in range(len(sdk)-2))
    declared_tools={t['function']['name'] for t in requests[0]['request'].get('tools',[])} if requests else set()
    state=load(run/'status.json',{});meta=load(run/'capture/trajs.json',{}).get('metadata',{});index=load(out/'evidence_index.json',[])
    errors=validate(feedback,index,out)
    blockers=[]
    requirements={
        'execution_complete':feedback['status']=='complete' and state.get('status')=='completed',
        'model_config_exact':bool(requests) and all(r.get('actual_model')=='gpt-6.1-terra' and r.get('reasoning_effort')=='low' for r in requests),
        'per_run_request_cap':0<len(requests)<=12,
        'real_scene_inspection':any(r['operation']=='inspect_scene' and r['status']=='ok' for r in records),
        'diagnostic_image_actual_model_chain':any(c['successful_model_response'] and c['image_input_before_feedback_write'] for c in chains),
        'generated_image_evidence_cited':any(c['cited_in_actual_feedback'] for c in chains),
        'frozen_J_actual_request_loaded':j_loaded,
        'schema_evidence_valid':not errors,
        'versions_match_actual':feedback['evaluation_id']==ident and feedback['evaluator_version']=='0.1.0' and feedback['capability_version']==j['capability_version'],
        'original_inputs_unchanged':bool(summary.get('input_preservation')) and all(summary['input_preservation'].values()),
        'readonly_allowed_input_mounts':read_only_boundary,
        'no_arbitrary_shell_or_edit_tools':'Bash' not in declared_tools and 'Edit' not in declared_tools,
        'four_or_fewer_extra_views':sum(r['operation'] in ['render_view','render_closeup'] and not r.get('baseline',False) for r in records)<=4,
        'owned_runtime_processes_stopped':state.get('owned_processes_stopped') is True,
        'temporary_auth_removed':not (run/'backend_home/auth.json').exists(),
        'only_feedback_writes':all(w['arguments'].get('file_path')=='/app/feedback.json' for w in writes),
    }
    for k,v in requirements.items():
        if not v:blockers.append(k)
    return {'id':ident,'passed':not blockers,'blockers':blockers,'requirements':requirements,'feedback_validation_errors':errors,
        'sdk_session_id':meta.get('ResultMessage',{}).get('session_id'),'model_requests':len(requests),'model_responses':len(responses),
        'usage_missing_requests':max(0,len(requests)-len(usage)),'tokens':summary.get('known_token_usage'),
        'elapsed_seconds':summary.get('elapsed_seconds'),'tool_operations':dict(Counter(r['operation'] for r in records)),
        'tool_statuses':dict(Counter(r['status'] for r in records)),'diagnostic_image_chains':chains,
        'main_defects':len(feedback['main_defects']),'additional_observations':len(feedback['additional_observations']),
        'technical_findings':len(feedback['technical_findings']),'pipeline_enabled':False,
        'causal_or_human_alignment_improvement_claimed':False}

def main():
    cases=[audit_case(c) for c in ['E001','E002','E003','E001-repeat']]
    ids=[c.get('sdk_session_id') for c in cases];total=sum(c.get('model_requests',0) for c in cases)
    actual_total=sum(len(p.read_text().splitlines()) for p in (ROOT/'acceptance/e2e').glob('*/runtime/bridge/model_requests.jsonl'))
    tools=load(ROOT/'acceptance/tool_test_02/results.json',{});disabled=load(ROOT/'acceptance/adapter_disabled_test.json',{})
    adapter=load(ROOT/'acceptance/e2e/E003/adapter_result.json',{})
    blockers=[c['id']+':'+x for c in cases for x in c['blockers']]
    if tools.get('status')!='passed':blockers.append('Core actual tool/failure tests not passed')
    if len(set(ids))!=4 or None in ids:blockers.append('Four fresh SDK sessions not proven')
    if actual_total>96:blockers.append('Total model budget exceeded')
    if disabled.get('status')!='passed' or adapter.get('status')!='complete' or adapter.get('pipeline_enabled') is not False or adapter.get('promotion_signal') is not None:blockers.append('Offline disabled-adapter contract failed')
    totals={k:sum((c.get('tokens') or {}).get(k,0) for c in cases) for k in ['input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens']}
    repeated=[]
    for ident in ['E001','E001-repeat']:
        f=load(ROOT/'acceptance/e2e'/ident/'feedback.json',{})
        repeated.append({'evaluation_id':ident,'status':f.get('status'),'main_defect_count':len(f.get('main_defects',[])),
            'object_id_sets':[d['object_ids'] for d in f.get('main_defects',[])],'problems':[d['problem'] for d in f.get('main_defects',[])]})
    write(ROOT/'private/repeat_output_comparison.json',{'same_state':True,'records':repeated,'exact_problem_text_intersection':list(set(repeated[0]['problems'])&set(repeated[1]['problems'])),
        'interpretation':'Interface/resource/evidence acceptance only; language differences are retained, no matching model or claimed semantic accuracy.'})
    result={'status':'passed' if not blockers else 'failed','blockers':blockers,'cases':cases,'total_model_requests_all_attempts':actual_total,
        'hard_request_cap':96,'token_totals_observed':totals,'missing_usage_requests':sum(c.get('usage_missing_requests',0) for c in cases),
        'currency_cost':None,'outer_codex_controller_usage_included':False,'pipeline_enabled':False,'human_alignment_validation':'provisional',
        'actual_tool_tests':tools.get('status'),'adapter_default_disabled':disabled.get('status')=='passed','offline_adapter_test':adapter.get('status'),
        'human_answers_or_target_gt_mounted':False,'ready_signal_not_written_by_this_audit':True}
    write(ROOT/'acceptance/acceptance_audit.json',result)
    print(json.dumps({'status':result['status'],'blockers':blockers,'actual_requests':actual_total,'case_results':[(c['id'],c['passed']) for c in cases]},ensure_ascii=False))

if __name__=='__main__':main()
