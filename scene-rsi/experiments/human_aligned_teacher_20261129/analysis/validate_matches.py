"""Check quote/index evidence, not semantic truth; do not auto-promote matches."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def full_match_eligible(match):
    checks=match.get('identity_checks',{})
    return (checks.get('object')=='same' and checks.get('actual_issue')=='same'
            and all(checks.get(key)!='different' for key in ['side','region','relation']))


def selected_outputs():
    selected={p.parents[1].name:p for p in (ROOT/'analysis/matching_runs').glob('*/workspace/defect_matches.json')}
    # Only the one documented, identical-input engineering retry is eligible.
    retry=ROOT/'analysis/matching_retries/P002-R1/workspace/defect_matches.json'
    if 'P002' not in selected and retry.exists():selected['P002']=retry
    return selected


def main():
    rows=[]
    for ident,p in sorted(selected_outputs().items()):
        source=json.loads((ROOT/'analysis/matching_inputs'/ident/'comparison_input.json').read_text())
        output=json.loads(p.read_text());issues=[]
        units={unit['id']:unit for unit in output.get('human_evidence_units',[])}
        for unit in units.values():
            quote=unit.get('verbatim_excerpt','')
            if not quote or quote not in source['human_original'].get('reason',''):issues.append('Human excerpt is not verbatim: '+unit['id'])
        supplied=set(source['masked_reviews']);produced={r['review_id'] for r in output.get('reviews',[])}
        if supplied!=produced:issues.append('Missing or extra review key')
        for review in output.get('reviews',[]):
            observations=source['masked_reviews'].get(review['review_id'],{}).get('observations',[])
            for match in review.get('matches',[]):
                if match.get('status') not in ['match','partial','unmatched','uncertain']:issues.append('Invalid match status')
                if match.get('human_unit') not in units:issues.append('Unknown human evidence unit')
                selected=match.get('teacher_observation_indices',[])
                if any(not isinstance(i,int) or i<0 or i>=len(observations) for i in selected):issues.append('Invalid observation index');continue
                quote=match.get('teacher_quote','')
                if quote and not any(quote in json.dumps(observations[i],ensure_ascii=False) for i in selected):issues.append('Teacher quote is not verbatim at cited index')
                if match.get('human_verified_status') is not None:issues.append('Model cannot supply human verification')
                if match.get('status')=='match' and not all(match.get(k) for k in ['object_comparison','actual_issue_comparison','rationale']):issues.append('Category-only or insufficient match evidence')
                if match.get('status')=='match' and not full_match_eligible(match):issues.append('Full match lacks compatible object/issue/side/relation evidence')
        rows.append({'id':ident,'proposal_file':str(p),'quote_index_checks_passed':not issues,
                     'issues':issues,'semantic_truth_verified':False,'human_reviewed':False})
    (ROOT/'analysis/matching_attempt_selection.json').write_text(json.dumps({key:str(value) for key,value in selected_outputs().items()},indent=2))
    (ROOT/'analysis/match_evidence_validation.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print('Evidence checks',sum(row['quote_index_checks_passed'] for row in rows),'/',len(rows),'; semantic decisions still require human review.')


if __name__=='__main__':main()
