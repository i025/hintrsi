"""Offline anonymous human issue matching; private method maps never enter HTML."""
from collections import defaultdict
import json
import random
import shutil
import zipfile
from common import ROOT,read,write

def main():
    out=ROOT/'human_attention_review'
    cases=read(ROOT/'private/cases.json');humans={u['id']:u for u in read(ROOT/'private/human_defect_units.json')}
    outputs={o['output_id']:o for o in read(ROOT/'private/teacher_outputs.json')}
    teacher_units={u['id']:u for u in read(ROOT/'private/teacher_defect_units.json')}
    rows=[r for r in read(ROOT/'private/human_teacher_matrix.json') if r['mode']=='blind' and r['status']!='missing_output']
    rng=random.Random(301101);anon={}
    for case in cases:
        ids=sorted({o['output_id'] for o in outputs.values() if o['case']==case['id'] and o['mode']=='blind' and o['available']});rng.shuffle(ids)
        anon.update({ident:f'匿名评价 {i+1}' for i,ident in enumerate(ids)})
    grouped={}
    for row in rows:
        raw=outputs[row['output_id']]['actual_output']
        key=(row['human_unit'],json.dumps(raw,ensure_ascii=False,sort_keys=True),row['status'])
        if key not in grouped:grouped[key]=[]
        grouped[key].append(row)
    tasks=[];private={}
    for matches in grouped.values():
        row=matches[0];hu=humans[row['human_unit']];raw=outputs[row['output_id']]['actual_output'];ident=f'ATT{len(tasks)+1:04d}'
        ranks=sorted({r for m in matches for r in m['teacher_observation_priorities']})
        tasks.append({'id':ident,'case':row['case'],'human_unit_id':hu['id'],'task_kind':'human_defect_match',
            'human_quote':hu['original_human_quote'],'human_side':hu['candidate_side'],
            'human_region':hu['image_region'],'human_severity':hu['explicit_human_severity'],
            'human_priority':hu['explicit_human_priority'],'human_uncertainties':hu['uncertainties'],
            'researcher_flags':hu['researcher_flags'],'teacher_label':anon[row['output_id']],
            'proposed_status':row['status'],'teacher_quotes':row['teacher_quotes'],
            'actual_observation_priorities':ranks,'teacher_original':raw,'merged_identical_records':len(matches),
            'suggestion_is_human_truth':False})
        private[ident]={'matrix_ids':[m['id'] for m in matches],'conditions':[m['condition'] for m in matches],
            'actual_output_ids':[m['output_id'] for m in matches],'actual_sources':[m['teacher_actual_source'] for m in matches]}
    # Cover all specific human issues, emphasizing disagreement but sampling agreement.
    lookup=defaultdict(list)
    for t in tasks:lookup[t['human_unit_id']].append(t)
    priority=set();reasons={}
    for uid,sub in lookup.items():
        shuffled=list(sub);rng.shuffle(shuffled)
        disagreement=len({x['proposed_status'] for x in sub})>1
        chosen=shuffled[:1]  # Each actual human defect has at least one default review.
        if disagreement:chosen+=shuffled[1:2]
        for t in chosen:priority.add(t['id']);reasons[t['id']]='cover issue; disagreement' if disagreement else 'cover issue; agreement/unknown'
    agreement=[t for t in tasks if t['proposed_status']=='full' and t['id'] not in priority];rng.shuffle(agreement)
    for t in agreement[:20]:priority.add(t['id']);reasons[t['id']]='agreement audit sample'
    # Additional findings stay unconfirmed and are not labelled false positives.
    extras=read(ROOT/'private/additional_findings_to_review.json');seen={}
    for x in extras:
        if x['mode']!='blind':continue
        tu=teacher_units[x['teacher_unit']];key=(x['case'],json.dumps(tu['raw'],sort_keys=True,ensure_ascii=False))
        if key in seen:private[seen[key]]['teacher_unit_ids'].append(tu['id']);continue
        ident=f'EXT{len(seen)+1:04d}';seen[key]=ident
        tasks.append({'id':ident,'case':x['case'],'task_kind':'additional_finding','human_quote':None,
            'teacher_label':anon[x['output_id']],'teacher_original':tu['raw'],
            'proposed_status':'unassessed','actual_observation_priorities':[tu['actual_numeric_priority']] if tu['actual_numeric_priority'] is not None else [],
            'suggestion_is_human_truth':False})
        private[ident]={'teacher_unit_ids':[tu['id']],'condition':x['condition'],'actual_source':tu['actual_source']}
    extra_cases=defaultdict(list)
    for t in tasks:
        if t['task_kind']=='additional_finding':extra_cases[t['case']].append(t)
    for sub in extra_cases.values():
        rng.shuffle(sub)
        for t in sub[:1]:priority.add(t['id']);reasons[t['id']]='case-balanced additional-finding audit'
    for t in tasks:t['priority_queue']=t['id'] in priority
    quick=set();bycase=defaultdict(list)
    for t in tasks:
        if t['priority_queue']:bycase[t['case']].append(t)
    for sub in bycase.values():
        rng.shuffle(sub)
        if sub:quick.add(sub[0]['id'])
    full_audit=[t for t in tasks if t['priority_queue'] and t.get('proposed_status')=='full' and t['id'] not in quick]
    rng.shuffle(full_audit)
    quick.update(t['id'] for t in full_audit[:8])
    remaining=[t for t in tasks if t['priority_queue'] and t['id'] not in quick];rng.shuffle(remaining)
    quick.update(t['id'] for t in remaining[:max(0,48-len(quick))])
    for t in tasks:t['quick_queue']=t['id'] in quick
    data={'schema_version':'human-attention-review-v1','annotation_kind':'retrospective_human_defect_matching',
        'case_count':len(cases),'cases':[{'id':c['id'],'batch':c['batch'],'kind':c['kind'],'images':c['images'],'human_original':c['human_original']} for c in cases],
        'tasks':tasks,'provisional_only':True,'human_answers':{},'new_model_calls':0,
        'priority_queue_sampling':'One record per human defect; one extra when suggestions disagree; up to20 full-match agreement audits; one additional finding per case. Full pool remains accessible.'}
    write(out/'review_data.json',data)
    template=(ROOT/'analysis/review_template.html').read_text()
    (out/'index.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')))
    write(ROOT/'private/attention_review_condition_mapping.json',private)
    write(ROOT/'private/attention_review_sampling.json',{'default_quick_count':len(quick),'full_priority_count':len(priority),'total_tasks':len(tasks),'selection_reasons':reasons,
        'full_pool_available':True,'sampling_does_not_create_human_truth':True})
    with zipfile.ZipFile(ROOT/'human_attention_review.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(ROOT))
    print('Built anonymous offline review:',len(tasks),'total tasks;',len(priority),'default priority tasks; human answers empty.')

if __name__=='__main__':main()
