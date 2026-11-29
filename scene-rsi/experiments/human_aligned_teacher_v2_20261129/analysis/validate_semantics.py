"""Verify cited text exists; this does not validate semantic matches or visual truth."""
from collections import Counter
import csv
from reviews import ROOT,read,write,selected,semantic_review_path

def strings(value):
    if isinstance(value,str):yield value
    elif isinstance(value,dict):
        for item in value.values():yield from strings(item)
    elif isinstance(value,list):
        for item in value:yield from strings(item)

def main():
    from normalize_semantic_quotes import normalize
    for directory in (ROOT/'analysis/semantic_runs').glob('*'):
        if directory.is_dir():normalize(directory)
    cases=[];counts={};proxy_rows=[]
    for job in read(ROOT/'configs/jobs/semantic_comparisons.json',[]):
        ident=job['case'];file=semantic_review_path(selected(job))
        if not file.exists():continue
        original=read(ROOT/'analysis/semantic_inputs'/ident/'comparison_input.json')
        proposal=read(file);human=list(strings(original['human_original']));units={x['id']:x for x in proposal.get('human_units',[])};records=[]
        for unit in units.values():unit['quote_exists_in_human']=bool(unit.get('verbatim_excerpt')) and any(unit['verbatim_excerpt'] in s for s in human)
        for review in proposal.get('reviews',[]):
            masked=review['review_id'];raw=original['masked_reviews'].get(masked);teacher=list(strings(raw));verified=[]
            for match in review.get('matches',[]):
                unit=units.get(match.get('human_unit'),{});quote=match.get('teacher_quote','')
                verified.append(dict(match,human_quote_exists=unit.get('quote_exists_in_human',False),teacher_quote_exists=isinstance(quote,str) and bool(quote) and (any(quote in s for s in teacher) or quote in __import__('json').dumps(raw,ensure_ascii=False)),human_confirmed=False))
            available=raw is not None and raw.get('blind') is not None
            records.append({'review_id':masked,'matches':verified,'human_confirmed':False,'actual_teacher_output_available':available})
            condition=read(ROOT/'private/semantic_condition_mapping.json')[ident].get(masked,'unknown');key=(condition,job['split'],original.get('case_kind','unknown'))
            key='|'.join(key);count=counts.setdefault(key,Counter())
            if not available:
                proxy_rows.append({'case':ident,'split':job['split'],'kind':original.get('case_kind'),'condition':condition,'quote_verified_model_derived_human_units':None,
                    'proposed_full_matches_with_real_quotes':None,'proposed_partial_matches_with_real_quotes':None,'units_without_matching_proposal':None,
                    'human_match_confirmation':False,'scope':'No actual Teacher output available; not evaluated, not zero recall or a normal failure.'})
                count['not_evaluated_no_prediction']+=1
                continue
            for row in verified:
                count['proposed_matches']+=1
                if not row['human_quote_exists']:count['invalid_human_quote']+=1;continue
                count['human_quote_verified']+=1
                if row['status'] in ['match','partial'] and row['teacher_quote_exists']:count['provisional_'+row['status']]+=1
                elif row['status'] in ['unmatched','uncertain']:count['provisional_'+row['status']]+=1
                else:count['unverified_proposal']+=1
            verified_units={u['id'] for u in units.values() if u['quote_exists_in_human']}
            matched={m['human_unit'] for m in verified if m['human_quote_exists'] and m['teacher_quote_exists'] and m['status']=='match'}
            partial={m['human_unit'] for m in verified if m['human_quote_exists'] and m['teacher_quote_exists'] and m['status']=='partial'}
            assessed={m['human_unit'] for m in verified if m['human_quote_exists']}
            proxy_rows.append({'case':ident,'split':job['split'],'kind':original.get('case_kind'),'condition':condition,'quote_verified_model_derived_human_units':len(verified_units),
                'proposed_full_matches_with_real_quotes':len(matched),'proposed_partial_matches_with_real_quotes':len(partial),
                'units_without_matching_proposal':len(verified_units-assessed),'human_match_confirmation':False,
                'scope':'Model-proposed unit extraction and matching, not strict human-confirmed recall or precision.'})
        cases.append({'id':ident,'units':list(units.values()),'reviews':records,'human_truth_validated':False})
    write(ROOT/'analysis/semantic_quote_validation.json',cases)
    write(ROOT/'analysis/provisional_semantic_counts.json',{'counts':counts,'interpretation':'Model-proposed, quote-checked matching only; neither human-confirmed recall nor strict defect precision. No missing severity/priority label imputed.'})
    write(ROOT/'analysis/provisional_semantic_metrics.json',proxy_rows)
    if proxy_rows:
        with (ROOT/'analysis/provisional_semantic_metrics.csv').open('w') as file:
            writer=csv.DictWriter(file,fieldnames=list(proxy_rows[0]));writer.writeheader();writer.writerows(proxy_rows)
    print('Validated text citations for',len(cases),'cases; semantic judgments remain pending human confirmation.')

if __name__=='__main__':main()
