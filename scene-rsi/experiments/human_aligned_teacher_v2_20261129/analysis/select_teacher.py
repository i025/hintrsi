"""Apply the prewritten conservative development-only retention contract."""
import argparse
import json
from datetime import datetime,timezone
from pathlib import Path
from reviews import ROOT,read,write,score,addition

def vector(measured):
    return [measured['regression']['correct'],measured['paired_correct'],measured['mechanisms']['check']['scene_correct'],measured['mechanisms']['check']['scene_answered']]

def complete(measured):
    return measured['regression']['available']==12 and measured['paired_available']==8 and measured['mechanisms']['check']['available']==4

def injection_checked(condition):
    found=[];instruction=addition(condition)
    for path in (ROOT/'runs').rglob('status.json'):
        if read(path).get('condition')!=condition:continue
        request=path.parent/'bridge/model_requests.jsonl'
        if not request.exists():continue
        with request.open() as file:first=next(file,'')
        if not first:continue
        messages=json.loads(first)['request']['messages']
        text='\n'.join(b.get('text','') for m in messages for b in m.get('content',[]) if isinstance(b,dict))
        found.append(instruction in text)
    return bool(found) and all(found)

def main():
    p=argparse.ArgumentParser();p.add_argument('--round',required=True);p.add_argument('--parent',required=True);p.add_argument('--candidates',required=True);a=p.parse_args()
    parent=score(a.parent);baseline=vector(parent);records=[]
    for candidate in a.candidates.split(','):
        measured=score(candidate);config=read(ROOT/'configs/candidates'/(candidate+'.json'),{});v=vector(measured)
        function=read(ROOT/'functional/runs'/candidate/'workspace/function_check.json')
        functionality_checked=not config.get('executable_files') or function is not None
        injected=injection_checked(candidate)
        valid=bool(config.get('artifact_present')) and not config.get('audit_issues') and config.get('proposal',{}).get('decision')=='propose' and functionality_checked and injected
        eligible=valid and complete(parent) and complete(measured) and all(x>=y for x,y in zip(v,baseline)) and any(x>y for x,y in zip(v,baseline))
        records.append({'condition':candidate,'vector':v,'eligible':eligible,'inputs_complete':complete(measured),'artifact_valid':valid,'measurements':measured,
            'executable_function_check':function,'functional_status_is_not_human_alignment':True,
            'actual_request_instruction_injection_checked':injected,
            'reason':'Measured development-only conservative gate; sparse semantic estimates are not automatic promotion truth.'})
    eligible=[x for x in records if x['eligible']]
    non_dominated=[x for x in eligible if not any(all(b>=c for b,c in zip(y['vector'],x['vector'])) and any(b>c for b,c in zip(y['vector'],x['vector'])) for y in eligible if y!=x)]
    retained=a.parent;reason='No eligible improvement; retain actual parent.'
    if len(non_dominated)==1:retained=non_dominated[0]['condition'];reason='Unique non-dominated eligible candidate.'
    elif non_dominated and len({tuple(x['vector']) for x in non_dominated})==1:
        retained=sorted(x['condition'] for x in non_dominated)[0];reason='Exactly equal measurements; frozen stable condition order.'
    elif non_dominated:reason='Incomparable eligible proposals; no invented weighted score, retain parent.'
    result={'round':a.round,'parent':a.parent,'parent_measurements':parent,'parent_vector':baseline,'candidates':records,'retained':retained,'reason':reason,
        'vector_fields':['first12_correct/12','second8_correct/8','reserved_mechanism_scene_correct/4','reserved_mechanism_answered/4'],
        'independent_labels_used':False,'decision_time_utc':datetime.now(timezone.utc).isoformat()}
    write(ROOT/'analysis/selection'/('round_'+a.round+'.json'),result)
    print('Round',a.round,'parent',a.parent,baseline,'candidates',[(x['condition'],x['vector'],x['eligible']) for x in records],'RETAINED',retained)

if __name__=='__main__':main()
