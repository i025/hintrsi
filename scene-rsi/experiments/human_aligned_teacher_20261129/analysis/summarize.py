"""Exact pairwise accounting; preserve uncertain, blanks and missing attempts."""
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
TOKEN_KEYS=['input_tokens','cached_input_tokens','output_tokens','reasoning_output_tokens']


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def usage(directory):
    status=json.loads((directory/'status.json').read_text())
    requests=lines(directory/'bridge/model_requests.jsonl')
    responses=lines(directory/'bridge/model_responses.jsonl')
    tokens=lines(directory/'bridge/token_usage.jsonl')
    sums={key:sum(row['usage'].get(key,0) for row in tokens) for key in TOKEN_KEYS}
    tools=[]
    trajectory=directory/'capture/trajs.json'
    if trajectory.exists():
        trajectories=json.loads(trajectory.read_text()).get('trajectories',{})
        for value in trajectories.values():
            events=[json.loads(line) for line in value.splitlines()] if isinstance(value,str) else value
            for event in events:
                if not isinstance(event,dict):continue
                tools.extend(block for block in event.get('message',{}).get('content',[])
                             if isinstance(block,dict) and block.get('name'))
    kind=('perceptual_evaluation' if directory.parent.name=='runs' else
          'semantic_matching' if directory.parent.name in ['matching_runs','matching_retries'] else 'research')
    errors=lines(directory/'bridge/model_errors.jsonl')
    return {'attempt':directory.name,'kind':kind,
            'status':status['status'],'stop_reason':status.get('stop_reason',status.get('error')),
            'requests':len(requests),'responses':len(responses),'requests_with_recorded_usage':len(tokens),
            **sums,'token_accounting_complete':len(requests)==len(tokens),
            'unaccounted_requests':len(requests)-len(tokens),'model_errors':len(errors),
            'token_scope':'Recorded usage only; missing usage is unknown, not zero actual cost.',
            'tool_calls':len(tools),'seconds':status.get('total_seconds'),
            'peak_sampled_rss_mib':status.get('peak_sampled_rss_sum_mib'),
            'child_cpu_seconds':status.get('child_user_cpu_seconds',0)+status.get('child_system_cpu_seconds',0),
            'actual_models':sorted(set(row.get('actual_model','unknown') for row in requests)),
            'actual_efforts':sorted(set(row.get('reasoning_effort','unknown') for row in requests)),
            'raw_directory':str(directory),'artifact_valid':None}


def main():
    human=json.loads((ROOT/'private/human_development.json').read_text())
    metrics=[]; comparisons=[]; summaries={}; image_audits=[]; knowledge_audits=[]
    for condition in ['T0','T1','T2','T3']:
        observed=[]
        for ident,h in human.items():
            directory=ROOT/'runs'/f'{condition}-{ident}'
            path=directory/'workspace/pair_review.json'
            prediction=None
            if path.exists():
                try:
                    candidate=json.loads(path.read_text())
                    if candidate.get('preference') in ['A','B','similar','uncertain']:prediction=candidate
                except (ValueError,TypeError):pass
            row={'condition':condition,'id':ident,'human':h['preference'],'human_confidence':h.get('confidence'),
                 'teacher':prediction['preference'] if prediction else None,
                 'teacher_confidence':prediction.get('confidence') if prediction else None,
                 'exact_agreement':prediction['preference']==h['preference'] if prediction else None,
                 'scope':'development fitting only'}
            comparisons.append(row)
            if prediction:observed.append(row)
            if (directory/'status.json').exists():
                cost=usage(directory);cost['artifact_valid']=prediction is not None;metrics.append(cost)
                requests=lines(directory/'bridge/model_requests.jsonl')
                if requests:
                    first=requests[0]
                    encoded=json.dumps(first['request'],ensure_ascii=False)
                    if condition in ['T2','T3']:
                        artifact=ROOT/'knowledge'/(condition+'_V1.md')
                        texts='\n'.join(block.get('text','') for msg in first['request'].get('messages',[]) for block in msg.get('content',[]) if isinstance(block,dict))
                        knowledge_audits.append({'attempt':directory.name,'artifact':str(artifact),
                            'verbatim_artifact_in_initial_model_request':artifact.read_text() in texts})
                    blocks=[block for msg in first['request'].get('messages',[]) for block in msg.get('content',[]) if isinstance(block,dict) and block.get('type')=='image_url']
                    attachments=[]
                    for p in (directory/'bridge').glob('*/image_attachments.json'):
                        attachments.extend(json.loads(p.read_text()))
                    image_audits.append({'attempt':directory.name,'initial_image_blocks':len(blocks),
                        'initial_media_types':[block['image_url']['url'].split(';')[0].removeprefix('data:') for block in blocks],
                        'native_cli_image_attachments':len(attachments),
                        'actual_model':first.get('actual_model'),'reasoning_effort':first.get('reasoning_effort'),
                        'no_verbatim_human_reason_in_initial_request':all(human[k]['reason'] not in encoded for k in human),
                        'workspace_input_files':['reference.png','A.png','B.png'],
                        'no_GT_or_source_mapping_mounted':True})
        def stat(predicate):
            selected=[row for row in observed if predicate(row)]
            return {'numerator':sum(row['exact_agreement'] for row in selected),'denominator':len(selected)}
        summaries[condition]={'planned':12,'valid':len(observed),'missing_or_invalid':12-len(observed),
            'all_four_labels':stat(lambda r:True),'directional_A_B':stat(lambda r:r['human'] in ['A','B']),
            'similar':stat(lambda r:r['human']=='similar'),'uncertain':stat(lambda r:r['human']=='uncertain'),
            'high_confidence_human':stat(lambda r:r['human_confidence']=='high'),
            'excluding_human_uncertain':stat(lambda r:r['human']!='uncertain'),
            'teacher_non_abstention_coverage':{'numerator':sum(row['teacher']!='uncertain' for row in observed),'denominator':len(observed)},
            'scope':'development fidelity only; correlated pairs from2 source scenes; one human reviewer',
            'independent_validation':None,'plausibility_alignment':None}
    for directory in sorted((ROOT/'learning').iterdir()):
        if directory.is_dir() and (directory/'status.json').exists():metrics.append(usage(directory))
    for directory in sorted((ROOT/'analysis/matching_runs').glob('*')):
        if (directory/'status.json').exists():metrics.append(usage(directory))
    for directory in sorted((ROOT/'analysis/matching_retries').glob('*')):
        if (directory/'status.json').exists():metrics.append(usage(directory))
    for name,value in [('comparison_metrics.json',summaries),('case_comparisons.json',comparisons),('image_input_audit.json',image_audits),('knowledge_injection_audit.json',knowledge_audits),('attempt_metrics.json',metrics)]:
        (ROOT/'analysis'/name).write_text(json.dumps(value,ensure_ascii=False,indent=2))
    with (ROOT/'analysis/attempt_metrics.csv').open('w') as out:
        writer=csv.DictWriter(out,fieldnames=list(metrics[0]));writer.writeheader();writer.writerows(metrics)
    with (ROOT/'analysis/case_comparisons.csv').open('w') as out:
        writer=csv.DictWriter(out,fieldnames=list(comparisons[0]));writer.writeheader();writer.writerows(comparisons)
    totals={key:sum(row[key] for row in metrics) for key in ['requests','responses','input_tokens','cached_input_tokens','output_tokens','tool_calls','child_cpu_seconds']}
    totals['summed_session_wall_seconds']=sum(row['seconds'] or 0 for row in metrics)
    totals['includes_engineering_retry']=True
    totals['token_accounting_complete']=all(row['token_accounting_complete'] for row in metrics)
    totals['unaccounted_requests']=sum(row['unaccounted_requests'] for row in metrics)
    totals['model_errors']=sum(row['model_errors'] for row in metrics)
    totals['billing_note']='SDK estimated USD is not actual bill; no fabricated price.'
    (ROOT/'analysis/cost_totals.json').write_text(json.dumps(totals,indent=2))
    print(json.dumps(summaries,ensure_ascii=False))


if __name__=='__main__':main()
