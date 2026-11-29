"""Actual routing/token/tool/resource accounting, including unsuccessful attempts."""
import csv
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from reviews import ROOT,read,write

def lines(path):
    if not path.exists():return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]

def main():
    rows=[]
    for scope in ['runs','learning/runs','functional/runs','pilot/guidance','pilot/students','analysis/semantic_runs']:
        for file in sorted((ROOT/scope).rglob('status.json')):
            directory=file.parent;status=read(file);bridge=directory/'bridge'
            usage=lines(bridge/'token_usage.jsonl');errors=lines(bridge/'model_errors.jsonl')
            requests=sum(1 for _ in (bridge/'model_requests.jsonl').open()) if (bridge/'model_requests.jsonl').exists() else 0
            responses=sum(1 for _ in (bridge/'model_responses.jsonl').open()) if (bridge/'model_responses.jsonl').exists() else 0
            traj=read(directory/'capture/trajs.json',{});tools={}
            for value in traj.get('trajectories',{}).values():
                events=[json.loads(line) for line in value.splitlines() if line.strip()] if isinstance(value,str) else value
                for event in events:
                    if not isinstance(event,dict):continue
                    for item in event.get('message',{}).get('content',[]):
                        if isinstance(item,dict) and item.get('name'):tools[item['name']]=tools.get(item['name'],0)+1
            workspace=directory/'workspace';role=status.get('role');delivery='not_assessed'
            if role=='student':
                new_scene=any((c/'artifacts').exists() and any((c/'artifacts').rglob('*.blend')) for c in (directory/'capture').glob('blender_*'))
                final=(workspace/'final.png').exists()
                delivery='new_scene_and_final_render' if new_scene and final else ('partial_delivery' if new_scene or final else 'no_modification_delivery')
            elif role=='teacher_learner':delivery='operational_artifact_present' if (workspace/'candidate/teacher.md').exists() else 'missing_operational_artifact'
            elif role=='teacher':delivery='guidance_delivered' if (workspace/'teacher_hint.md').exists() and (workspace/'guidance_review.json').exists() else 'missing_guidance'
            elif role=='semantic_comparison':delivery='derived_quote_serialization_normalized' if (workspace/'semantic_review.normalized.json').exists() else ('model_artifact_present' if (workspace/'semantic_review.json').exists() else 'missing_artifact')
            elif role=='perceptual_critic':delivery='model_artifact_present' if any((workspace/n).exists() for n in ['pair_review.json','progress_review.json','mechanism_review.json']) else 'missing_artifact'
            row={'attempt':directory.name,'scope':scope,'condition':status.get('condition'),'role':status.get('role'),'status':status.get('status'),
                'delivery_outcome':delivery,
                'stop_reason':status.get('stop_reason'),'started_beijing':datetime.fromtimestamp(status['started_at'],ZoneInfo('Asia/Shanghai')).isoformat(),
                'elapsed_seconds':status.get('total_seconds'),'seconds_limit':status.get('seconds_limit'),'model_requests':requests,'model_responses':responses,
                'usage_records':len(usage),'unaccounted_requests':max(0,requests-len(usage)),
                'input_tokens':sum(x.get('usage',{}).get('input_tokens',0) for x in usage),
                'output_tokens':sum(x.get('usage',{}).get('output_tokens',0) for x in usage),'cached_input_tokens':sum(x.get('usage',{}).get('cached_input_tokens',0) for x in usage),
                'reasoning_output_tokens':sum(x.get('usage',{}).get('reasoning_output_tokens',0) for x in usage),
                'usage_incomplete':len(usage)<requests,'backend_errors':len(errors),'tool_calls':sum(tools.values()),'tool_counts':json.dumps(tools),
                'blender_executions':len(list((directory/'capture').glob('blender_*'))),'peak_sampled_rss_sum_mib':status.get('peak_sampled_rss_sum_mib'),
                'child_cpu_seconds':sum(status.get(x,0) for x in ['child_user_cpu_seconds','child_system_cpu_seconds']),'directory':str(directory)}
            rows.append(row)
    write(ROOT/'analysis/attempt_metrics.json',rows)
    if rows:
        with (ROOT/'analysis/attempt_metrics.csv').open('w') as out:
            writer=csv.DictWriter(out,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    totals={k:sum(x.get(k) or 0 for x in rows) for k in ['model_requests','model_responses','input_tokens','output_tokens','cached_input_tokens','reasoning_output_tokens','unaccounted_requests','backend_errors','tool_calls','blender_executions','child_cpu_seconds']}
    totals.update(attempts=len(rows),incomplete_usage_attempts=sum(x['usage_incomplete'] for x in rows),money_cost=None,
                  money_cost_reason='No verified price/billing data; token totals with missing usage are observed lower bounds, not a fabricated currency estimate.')
    write(ROOT/'analysis/cost_totals.json',totals);print(json.dumps(totals,ensure_ascii=False))

if __name__=='__main__':main()
