"""Unweighted provisional counts, explicit unknowns, and literal camera screening."""
from collections import Counter,defaultdict
import re
from common import ROOT,CONDITIONS,read,write,table,strings

CAMERA=re.compile(r'\b(camera|viewpoint|framing|perspective|field of view|focal length)\b|相机|视角',re.I)

def distribution(rows):
    counts=Counter(r['status'] for r in rows);available=[r for r in rows if r['status']!='missing_output']
    bycase=defaultdict(list)
    for r in available:bycase[r['case']].append(r)
    macro={s:sum(sum(r['status']==s for r in case)/len(case) for case in bycase.values())/len(bycase) if bycase else None for s in ['full','partial','missed','contradictory','uncertain']}
    return {'human_defect_units':len(rows),'actual_output_units':len(available),'case_count_with_output':len(bycase),
        **{s:counts[s] for s in ['full','partial','missed','contradictory','uncertain','missing_output']},
        'macro_case_proposed_status_fraction':macro,'human_confirmed':False,'partial_match_weight':None,
        'interpretation':'Provisional existing-model suggestions; uncertain and missing are separate, not ordinary misses.'}

def main():
    matrix=read(ROOT/'private/human_teacher_matrix.json');units={u['id']:u for u in read(ROOT/'private/human_defect_units.json')}
    all_teacher_units=read(ROOT/'private/teacher_defect_units.json');observations=defaultdict(list)
    for u in all_teacher_units:
        if u['unit_kind']=='observed_defect':observations[u['output_id']].append(u)
    blind=[r for r in matrix if r['mode']=='blind'];groups=[]
    for dimension in ['all','batch','split','kind','scene','defect_nature','common_or_difference']:
        for condition in CONDITIONS:
            subset=[r for r in blind if r['condition']==condition]
            values=['all'] if dimension=='all' else sorted({str(r[dimension]) for r in subset})
            for value in values:
                sub=subset if dimension=='all' else [r for r in subset if str(r[dimension])==value]
                groups.append({'dimension':dimension,'group':value,'condition':condition,**distribution(sub)})
    write(ROOT/'results/provisional_attention_summary.json',groups);table(ROOT/'results/provisional_attention_summary.csv',groups)
    ranked=[]
    for condition in CONDITIONS:
        for batch in [1,2]:
            for k in [1,3,5]:
                subset=[r for r in blind if r['condition']==condition and r['batch']==batch and r['status']!='missing_output']
                row={'condition':condition,'batch':batch,'K':k,'human_units_with_output':len(subset),'full_linked_with_actual_rank_at_most_K':0,'partial_linked_with_actual_rank_at_most_K':0,
                     'matched_but_rank_unavailable':0,'ranked_lower_than_K':0,'no_supported_match_or_unknown':0,'human_confirmed':False,'next_priority_mapping':'Not guessed from words; separate target record.'}
                row.update(valid_full_order_human_units=0,invalid_or_missing_order_human_units=0,
                    full_definitely_in_top_K=0,full_possibly_in_top_K=0,partial_definitely_in_top_K=0,partial_possibly_in_top_K=0,
                    interpretation='Threshold counts are not strict Top-K with ties. Definite/possible Top-K uses actual complete numeric order; no arbitrary tie break.')
                for r in subset:
                    ranks=r['teacher_observation_priorities']
                    if r['status'] in ['full','partial']:
                        if not ranks:row['matched_but_rank_unavailable']+=1
                        elif min(ranks)<=k:row[r['status']+'_linked_with_actual_rank_at_most_K']+=1
                        else:row['ranked_lower_than_K']+=1
                    else:row['no_supported_match_or_unknown']+=1
                    obs=observations[r['output_id']]
                    valid=bool(obs) and all(isinstance(o['actual_numeric_priority'],(int,float)) and o['actual_numeric_priority']>0 for o in obs)
                    if not valid:row['invalid_or_missing_order_human_units']+=1;continue
                    row['valid_full_order_human_units']+=1
                    levels=defaultdict(set)
                    for o in obs:levels[o['actual_numeric_priority']].add(o['id'])
                    definite=set();possible=set();count=0
                    for rank,ids in sorted(levels.items()):
                        if count+len(ids)<=k:definite.update(ids)
                        if count<k:possible.update(ids)
                        count+=len(ids)
                    if r['status'] in ['full','partial']:
                        linked=set(r['teacher_unit_ids'])
                        if linked&definite:row[r['status']+'_definitely_in_top_K']+=1
                        if linked&possible:row[r['status']+'_possibly_in_top_K']+=1
                ranked.append(row)
    write(ROOT/'results/provisional_recall_at_k.json',ranked);table(ROOT/'results/provisional_recall_at_k.csv',ranked)
    priorities=[{'human_unit':u['id'],'explicit_human_priority':u['explicit_human_priority'],'formal_priority_alignment':None,
                 'reason':'No explicit ordered human rank or no human-confirmed issue match; text order not substituted.'} for u in units.values()]
    write(ROOT/'results/priority_alignment_availability.json',{'human_unit_count':len(units),'with_explicit_priority':sum(u['explicit_human_priority'] is not None for u in units.values()),
        'formal_priority_alignment':None,'units':priorities})
    # Select the actual comparison sessions (one artifact per cell, no technical retry duplication).
    outputs={x['output_id']:x for x in read(ROOT/'private/teacher_outputs.json')}
    selected_ids={r['output_id'] for r in blind if r['output_id']}
    # Include cases with no specific defect units in the denominator for camera mentions.
    for case in read(ROOT/'private/cases.json'):
        for condition in CONDITIONS:
            candidates=[o for o in outputs.values() if o['case']==case['id'] and o['condition']==condition and o['mode']=='blind' and o['available']]
            if candidates:selected_ids.add(sorted(candidates,key=lambda o:o['technical_retry'])[0]['output_id'])
    camera=[]
    for ident in sorted(selected_ids):
        o=outputs[ident];raw=o['actual_output'];observations=raw.get('observations',[])
        def target_text(x):return ' '.join(str(x.get(k,'')) for k in ['object','issue','category','relation'])
        leading=[x for x in observations if x.get('priority')==1]
        next_target=raw.get('next_priority')
        camera.append({'output_id':ident,'case':o['case'],'condition':o['condition'],
            'camera_term_mentioned':bool(CAMERA.search(' '.join(strings(raw)))),
            'numeric_priority_1_camera_term':any(CAMERA.search(target_text(x)) for x in leading),
            'next_target_camera_term':bool(CAMERA.search(next_target or '')),
            'camera_only_observation_screen':bool(observations) and all(CAMERA.search(target_text(x)) for x in observations),
            'raw_priority_1_observations':leading,'raw_next_target':next_target,
            'interpretation':'Literal screen requiring human/record review; mention is not over-attention, truth or a first repair by itself.',
            'human_confirmation':None})
    write(ROOT/'private/camera_attention_case_audit.json',camera)
    aggregated=[]
    for c in CONDITIONS:
        for batch in [1,2]:
            sub=[x for x in camera if x['condition']==c and x['case'].startswith('P' if batch==1 else 'Q')]
            aggregated.append({'condition':c,'batch':batch,'actual_case_outputs':len(sub),
                **{k:sum(x[k] for x in sub) for k in ['camera_term_mentioned','numeric_priority_1_camera_term','next_target_camera_term','camera_only_observation_screen']},
                'confirmed_excess_camera_attention':None,'camera_priority_requires_semantic_confirmation':True})
    write(ROOT/'results/camera_attention_summary.json',aggregated);table(ROOT/'results/camera_attention_summary.csv',aggregated)
    changes=[];lookup={(r['human_unit'],r['condition']):r for r in blind}
    for uid,unit in units.items():
        a=lookup[(uid,'T0')]
        for c in CONDITIONS[2:]:
            b=lookup[(uid,c)]
            if a['status'] in ['full','partial','missed','contradictory'] and b['status'] in ['full','partial','missed','contradictory'] and a['status']!=b['status']:
                changes.append({'human_unit':uid,'case':unit['case'],'compared_to':'T0','condition':c,'before':a['status'],'after':b['status'],
                    'before_matrix_id':a['id'],'after_matrix_id':b['id'],'causal_learning_improvement_proven':False,'human_confirmation':None})
    write(ROOT/'private/learning_changes.json',changes)
    gaps=[]
    for uid,unit in units.items():
        sub=[lookup[(uid,c)] for c in CONDITIONS if lookup[(uid,c)]['status']!='missing_output']
        if all(r['status'] in ['missed','uncertain'] for r in sub):
            gaps.append({'human_unit':uid,'case':unit['case'],'all_available_statuses':{r['condition']:r['status'] for r in sub},
                         'confirmed_common_miss':False,'interpretation':'No existing full/partial suggestion; unknown entries prevent claiming universal omission.'})
    write(ROOT/'private/common_gap_review_queue.json',gaps)
    print('Summarized',len(groups),'groups,',len(ranked),'ranked count cells,',len(changes),'provisional changes; no new matching.')

if __name__=='__main__':main()
