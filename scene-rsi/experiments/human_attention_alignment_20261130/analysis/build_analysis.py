"""Read every historical artifact; reuse semantic proposals without new models."""
from collections import Counter, defaultdict
import json
import re
import shutil
import sys
from common import ROOT,V1,V2,CONDITIONS,read,write,table,strings,quoted
from curation import DEFECTS,PROGRESS,INFERENCE,TOLERANCE,ALIASES,SIDES,TYPES,CROSS,EXPECTED,FLAGS

sys.path.insert(0,str(V2/'analysis'))
import reviews as historical

def pointer(value,path):
    """Resolve the simple property/index paths actually used by old matchers."""
    if not path:return None
    tokens=re.findall(r'\.([^\.\[\]]+)|\[(\d+)\]',path)
    try:
        for key,index in tokens:value=value[int(index)] if index else value[key]
        return value
    except (KeyError,IndexError,TypeError):return None

def main():
    labels={}
    for batch,name in [(1,'batch01.json'),(2,'batch02.json')]:
        source=V2/'data/originals'/name;shutil.copyfile(source,ROOT/'data/originals'/name)
        for ident,human in read(source)['annotations'].items():labels[ident.removesuffix('-F')]=(batch,human)
    mappings={x['id']:x for x in read(V1/'private/batch01_source_mapping.json')+read(V2/'private/batch02_source_mapping.json')}
    actual=[];bydir={};jobs=[]
    for p in sorted((V2/'configs/jobs').glob('*.json')):
        for job in read(p,[]):
            if not isinstance(job,dict) or 'directory' not in job:continue
            key=job['directory']
            if key not in bydir:bydir[key]=dict(job,job_list_sources=[str(p)]);jobs.append(bydir[key])
            else:bydir[key]['job_list_sources'].append(str(p))
    for ident in labels:
        if not ident.startswith('P'):continue
        for condition in CONDITIONS[:4]:
            directory=V1/'runs'/(condition+'-'+ident)
            jobs.append({'id':condition+'-'+ident,'case':ident,'condition':condition,'mode':'blind','split':'development','directory':str(directory),'origin':'V1'})
    selected={};inventory=[]
    for job in jobs:
        directory=__import__('pathlib').Path(job['directory']);mode=job.get('mode')
        if mode not in ['blind','progress','mechanism','guidance']:continue
        file=directory/'workspace'/historical.output_name(job)
        raw=read(file) if file.exists() else None
        item={'output_id':f'O{len(actual)+1:04d}','case':job.get('case'),'condition':job.get('teacher_version',job.get('condition')),
              'mode':mode,'split':job.get('split'),'origin':job.get('origin','V2'),'actual_source':str(file),'actual_output':raw,
              'available':raw is not None,'technical_retry':bool(job.get('technical_retry') or 'technical-retry' in directory.name),
              'status':read(directory/'status.json',{}),'same_workflow_as':'A_R1' if job.get('condition')=='FINAL_V2' else None}
        actual.append(item);inventory.append({k:v for k,v in item.items() if k!='actual_output'})
        if raw is not None:
            key=(job.get('case'),job.get('condition'),mode)
            # Existing evaluation selection used a retry only when the original had no artifact.
            if key not in selected or (selected[key]['technical_retry'] and not item['technical_retry']):selected[key]=item
    write(ROOT/'private/teacher_outputs.json',actual);write(ROOT/'results/teacher_output_inventory.json',inventory)

    cases=[];units=[];all_attention=[];semantics={};cross=[];asset_rows=[]
    old_sem=read(V1/'analysis/matching_attempt_selection.json');old_map=read(V1/'private/matcher_condition_mapping.json')
    new_map=read(V2/'private/semantic_condition_mapping.json')
    for ident,(batch,human) in sorted(labels.items()):
        mapping=mappings[ident]
        if batch==1:
            file=__import__('pathlib').Path(old_sem[ident]);proposal=read(file);source_units=proposal.get('human_evidence_units',[]);masked=old_map[ident]
        else:
            d=V2/'analysis/semantic_runs'/('semantic-'+ident)
            file=historical.semantic_review_path(d);proposal=read(file);source_units=proposal.get('human_units',[]);masked=new_map[ident]
        semantics[ident]={'source':str(file),'proposal':proposal,'mapping':masked}
        images={}
        for side in ['reference','a','b']:
            source=mapping.get('sources',{}).get(side) if batch==1 else (str(V2/'data/blind_images'/ident/({'reference':'reference.png','a':'A.png','b':'B.png'}[side])))
            if not source or not __import__('pathlib').Path(source).exists():continue
            destination=ROOT/'human_attention_review/assets'/ident/(side+__import__('pathlib').Path(source).suffix)
            destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,destination)
            images[side]=str(destination.relative_to(ROOT/'human_attention_review'))
            asset_rows.append({'case':ident,'kind':'image','source':source,'local_copy':str(destination),'exists':True})
        case={'id':ident,'batch':batch,'split':'historical_independent' if mapping['split']=='independent' else 'development',
              'kind':mapping.get('kind','controlled_pair'),'scene':mapping['source_scene'],'human_original':human,'images':images,
              'source_mapping':mapping,'semantic_source':str(file),'missing_formal_plausibility':True}
        cases.append(case)
        canonical_numbers=[n for n in DEFECTS.get(ident,[]) if f'{ident}-H{n}' not in ALIASES]
        types=dict(zip(canonical_numbers,TYPES.get(ident,[])))
        for u in source_units:
            number=int(u['id'][1:]);uid=ident+'-'+u['id'];kind='metadata_or_unspecified'
            if number in DEFECTS.get(ident,[]):kind='current_defect'
            elif number in INFERENCE.get(ident,[]):kind='hidden_cause_inference'
            elif number in TOLERANCE.get(ident,[]):kind='importance_or_tolerance'
            elif number in PROGRESS.get(ident,[]):kind='progress_or_difference'
            elif uid in ALIASES:kind='duplicate_evidence'
            source_path=u.get('source_path');structured=None
            if source_path and re.search(r'\.defects\[\d+\]',source_path):
                index=int(re.search(r'\.defects\[(\d+)\]',source_path)[1]);ds=human.get('defects',[])
                if index<len(ds) and isinstance(ds[index],dict):structured=ds[index]
            side=SIDES.get(ident,{}).get(number,'unknown')
            source_quote=u.get('verbatim_excerpt','');valid=quoted(source_quote,human)
            flags=[]
            if structured and structured.get('side') and side!='unknown' and structured['side'].lower()!=side.lower():flags.append('Structured side and researcher reading differ; preserve both.')
            flags.extend(FLAGS.get(uid,[]))
            unit={'id':uid,'case':ident,'batch':batch,'split':case['split'],'kind':case['kind'],'scene':case['scene'],
                  'information_type':kind,'is_canonical_defect':kind=='current_defect' and uid not in ALIASES,
                  'canonical_id':ALIASES.get(uid,uid),'original_human_quote':source_quote,'quote_verified':valid,
                  'human_source_path':source_path,'source_semantic_file':str(file),'original_semantic_unit':u,
                  'candidate_side':side,'side_is_researcher_interpretation':True,'structured_human_defect':structured,
                  'object':u.get('object',u.get('explicit_object_or_relation')),'other_objects':None,'relation':u.get('relation'),
                  'defect_nature':types.get(number,'unspecified'),'expected_correct_state':EXPECTED.get(uid),
                  'human_original_file':str(ROOT/'data/originals'/('batch01.json' if batch==1 else 'batch02.json')),
                  'human_original_record':ident if batch==1 else ident+'-F',
                  'explicit_human_severity':u.get('explicit_severity'),'explicit_human_priority':u.get('explicit_priority'),
                  'image_region':structured.get('region') if structured else None,'common_or_difference':'common' if side=='both' else ('one_candidate' if side in ['A','B'] else 'unknown'),
                  'interpretation':u.get('interpretation'),'uncertainties':u.get('uncertainties',u.get('inference_limits')),
                  'researcher_flags':flags,'human_match_confirmation':None}
            all_attention.append(unit)
            if unit['is_canonical_defect']:units.append(unit)
        if ident in CROSS:
            same=[c for c in labels if c<ident and c.startswith('Q') and mappings[c]['source_scene']==mapping['source_scene']]
            cross.append({'case':ident,'quote':CROSS[ident][1],'possible_same_scene_predecessors':same,'confirmed_antecedent':None,'inherited_defects':[],
                          'status':'unresolved; source-scene identity does not identify the referenced issues'})
    write(ROOT/'private/cases.json',cases);write(ROOT/'private/human_attention_units.json',all_attention)
    write(ROOT/'private/human_defect_units.json',units);table(ROOT/'private/human_defect_units.csv',units)
    write(ROOT/'private/cross_case_references.json',cross)

    teacher_units=[];byoutput=defaultdict(list)
    def add(item,path,value,kind,rank=None):
        uid=f'TDU{len(teacher_units)+1:05d}'
        data={'id':uid,'output_id':item['output_id'],'case':item['case'],'condition':item['condition'],'mode':item['mode'],
              'actual_source':item['actual_source'],'json_path':path,'unit_kind':kind,'raw':value,
              'actual_numeric_priority':rank if isinstance(rank,(int,float)) and not isinstance(rank,bool) else None,
              'priority_inferred_from_order':False,'human_validated':False}
        if isinstance(value,dict):
            data.update({k:value.get(k) for k in ['side','object','region','relation','issue','evidence','severity','uncertainty']})
        teacher_units.append(data);byoutput[item['output_id']].append(data)
    for item in actual:
        raw=item['actual_output']
        if not isinstance(raw,dict):continue
        for key,value in raw.items():
            if key in ['observations','visible_defects'] and isinstance(value,list):
                for i,v in enumerate(value):add(item,f'$.{key}[{i}]',v,'observed_defect',v.get('priority') if isinstance(v,dict) else None)
            elif key in ['reason','next_priority']:add(item,'$.'+key,value,'explicit_next_target' if key=='next_priority' else 'reason',1 if key=='next_priority' and value else None)
            elif key in ['technical_diagnoses','recommended_next_changes','fixed','remaining','worsened','introduced','scene_progress','presentation_progress','overall_progress']:
                for i,v in enumerate(value if isinstance(value,list) else [value]):add(item,f'$.{key}[{i}]' if isinstance(value,list) else '$.'+key,v,'technical_diagnosis' if key=='technical_diagnoses' else 'progress_or_guidance')
        if item['mode']=='guidance':
            hint=__import__('pathlib').Path(item['actual_source']).with_name('teacher_hint.md')
            if hint.exists():add(item,'teacher_hint.md',hint.read_text(),'actual_student_guidance')
    # Append remaining categorical progress/mechanism evidence, preserving all
    # previously assigned unit IDs used by the already released offline page.
    for item in actual:
        raw=item['actual_output']
        if not isinstance(raw,dict):continue
        for key in ['substantive_scene_progress','presentation_change','scene_evidence','camera_evidence']:
            if key in raw:add(item,'$.'+key,raw[key],'mechanism_evidence' if key.endswith('_evidence') else 'progress_or_guidance')
    write(ROOT/'private/teacher_defect_units.json',teacher_units);table(ROOT/'private/teacher_defect_units.csv',teacher_units)

    matrix=[];extra=[]
    for case in cases:
        ident=case['id'];sem=semantics[ident];proposals={sem['mapping'][r['review_id']]:r for r in sem['proposal'].get('reviews',[]) if r['review_id'] in sem['mapping']}
        hu=[u for u in units if u['case']==ident]
        for condition in CONDITIONS:
            for mode in ['blind','progress']:
                item=selected.get((ident,condition,mode));raw=item['actual_output'] if item else None
                source_review=proposals.get(condition,{})
                for unit in hu:
                    proposed=[m for m in source_review.get('matches',[]) if m.get('human_unit')==unit['id'].split('-')[-1]]
                    channel_matches=[]
                    for m in proposed:
                        path=m.get('teacher_path','');specified='progress' if 'progress_separate_session' in path else ('blind' if '.blind.' in path else None)
                        if specified and mode!=specified:continue
                        if not specified and mode!='blind':continue
                        channel_matches.append(m)
                    statuses=[];links=[];ranks=[];quotes=[];details=[]
                    for m in channel_matches:
                        status={'match':'full','partial':'partial','unmatched':'missed','uncertain':'uncertain','contradictory':'contradictory'}.get(m.get('status'),'uncertain')
                        q=m.get('teacher_quote','');valid_quote=quoted(q,raw)
                        if status in ['full','partial','contradictory'] and not valid_quote:status='uncertain'
                        statuses.append(status);quotes.append(q)
                        indices=m.get('teacher_observation_indices',[])
                        match_index=re.search(r'\.observations\[(\d+)\]',m.get('teacher_path',''))
                        if match_index:indices=list(set(indices+[int(match_index[1])]))
                        for tu in byoutput.get(item['output_id'] if item else '',[]):
                            if tu['unit_kind']!='observed_defect':continue
                            idx=int(re.search(r'\[(\d+)\]',tu['json_path'])[1])
                            if (indices and idx in indices and valid_quote and quoted(q,tu['raw'])) or (not indices and valid_quote and quoted(q,tu['raw'])):
                                links.append(tu['id'])
                                if tu['actual_numeric_priority'] is not None:ranks.append(tu['actual_numeric_priority'])
                        details.append(dict(m,teacher_quote_verified=valid_quote))
                    if raw is None:status='missing_output'
                    elif not unit['quote_verified']:status='uncertain'
                    elif not statuses:status='uncertain'
                    elif len(set(statuses))==1:status=statuses[0]
                    else:status='uncertain'  # Conflicting suggestions are not resolved by selecting the best.
                    matrix.append({'id':f'MX{len(matrix)+1:05d}','human_unit':unit['id'],'case':ident,'batch':case['batch'],'split':case['split'],'kind':case['kind'],'scene':case['scene'],
                        'condition':condition,'mode':mode,'defect_nature':unit['defect_nature'],'common_or_difference':unit['common_or_difference'],
                        'status':status,'status_source':'existing_model_proposal' if channel_matches else 'no_existing_semantic_assessment',
                        'human_confirmed':False,'output_id':item['output_id'] if item else None,'teacher_actual_source':item['actual_source'] if item else None,
                        'teacher_unit_ids':sorted(set(links)),'teacher_observation_priorities':sorted(set(ranks)),'teacher_quotes':quotes,'original_match_proposals':details,
                        'missing_priority_is_not_low_priority':True,'new_semantic_matching_run':False})
                if raw is not None:
                    linked={t for row in matrix if row['case']==ident and row['condition']==condition and row['mode']==mode and row['status'] in ['full','partial'] for t in row['teacher_unit_ids']}
                    for tu in byoutput[item['output_id']]:
                        if tu['unit_kind']=='observed_defect' and tu['id'] not in linked:
                            extra.append({'teacher_unit':tu['id'],'case':ident,'condition':condition,'mode':mode,'output_id':item['output_id'],
                                          'status':'unlinked finding; could be true, overlapping, or an unassessed human issue','human_validity':None,'worth_fixing':None})
    write(ROOT/'private/human_teacher_matrix.json',matrix);table(ROOT/'private/human_teacher_matrix.csv',matrix)
    write(ROOT/'private/additional_findings_to_review.json',extra)
    guidance=[]
    for initial in read(V2/'configs/all_pilot_initial_states.json'):
        for item in actual:
            if item['mode']=='guidance' and item['case']==initial['id']:
                guidance.append({'output_id':item['output_id'],'source_human_case':initial['source_case'],'same_initial_state_side':initial['source_side'],
                    'source_scene':initial['source_scene'],'execution_id':initial['execution_id'],'status':'Existing guidance fully indexed; no previous semantic match for this guidance session.',
                    'human_match_confirmation':None,'not_same_input_as_pair_comparison':True})
    write(ROOT/'private/guidance_state_crosswalk.json',guidance)
    # Source records explicitly preserve repeated states; no new Blender execution.
    sources=set();trajectories=set();code=set();blends=set()
    for c in cases:
        for side in ['a','b']:
            data=c['source_mapping'].get(side)
            if not isinstance(data,dict):continue
            if data.get('trajectory'):trajectories.add(data['trajectory'])
            code.update(data.get('code',[]));blends.update(data.get('scene_states',[]))
    source_inventory=[]
    for kind,paths in [('trajectory',trajectories),('code',code),('blend',blends)]:
        for name in sorted(paths):
            path=__import__('pathlib').Path(name);row={'kind':kind,'path':name,'exists':path.exists()}
            if path.exists():
                row['bytes']=path.stat().st_size
                if kind=='trajectory':
                    try:d=json.loads(path.read_text());row['read_complete']=True;row['top_level_type']=type(d).__name__;row['top_level_count']=len(d)
                    except (ValueError,UnicodeError):row['read_complete']=False
                elif kind=='code':row['lines_read']=len(path.read_text().splitlines());row['read_complete']=True
                else:row['header']=path.open('rb').read(12).decode(errors='replace');row['execution']='not rerun; historical inspections reused'
            source_inventory.append(row)
    correlated=[]
    for c in cases:
        m=c['source_mapping']
        for side in ['a','b']:
            d=m.get(side)
            if isinstance(d,dict):identity=d.get('image_source')
            else:identity=m.get('sources',{}).get(side)
            if identity:correlated.append({'case':c['id'],'side':side,'actual_state_image':identity,'scene':c['scene']})
    clusters=defaultdict(list)
    for row in correlated:clusters[row['actual_state_image']].append({'case':row['case'],'side':row['side']})
    write(ROOT/'private/state_correlation_groups.json',[{'source_image':key,'occurrences':value,'independent_samples':False} for key,value in clusters.items() if len(value)>1])
    write(ROOT/'results/source_asset_inventory.json',source_inventory+asset_rows)
    table(ROOT/'results/teacher_output_inventory.csv',inventory)
    write(ROOT/'results/coverage.json',{'human_cases':len(cases),'batches':dict(Counter(c['batch'] for c in cases)),
        'all_attention_units':len(all_attention),'canonical_current_defect_units':len(units),'teacher_actual_output_records':len(actual),
        'available_teacher_outputs':sum(x['available'] for x in actual),'teacher_units':len(teacher_units),'matrix_rows':len(matrix),
        'new_model_calls':0,'frozen_teachers_modified':False,'third_batch_answers_used':False,'source_trajectory_files_read':len(trajectories),'source_code_files_read':len(code),'source_blends_indexed':len(blends),
        'cross_case_references_inherited':0,'semantics_status':'existing model suggestions, not human confirmed'})
    print(json.dumps(read(ROOT/'results/coverage.json'),ensure_ascii=False))

if __name__=='__main__':main()
