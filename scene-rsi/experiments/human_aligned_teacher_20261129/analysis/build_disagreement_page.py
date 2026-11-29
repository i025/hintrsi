"""Local user review of proposed semantic matches; defaults contain no verdicts."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    human=json.loads((ROOT/'private/human_development.json').read_text())
    mapping=json.loads((ROOT/'private/matcher_condition_mapping.json').read_text())
    validations={x['id']:x for x in json.loads((ROOT/'analysis/match_evidence_validation.json').read_text())}
    selected=json.loads((ROOT/'analysis/matching_attempt_selection.json').read_text())
    data=[]
    for ident,h in human.items():
        reviews={c:json.loads((ROOT/'runs'/f'{c}-{ident}'/'workspace/pair_review.json').read_text()) for c in ['T0','T1','T2','T3']}
        p=Path(selected[ident]) if ident in selected else None
        match=json.loads(p.read_text()) if p and p.exists() else None
        data.append({'id':ident,'human':h,'reviews':reviews,'matching_proposal':match,
                     'condition_mapping':mapping[ident],'evidence_validation':validations.get(ident),
                     'images':{k:f'../data/blind_inputs/{ident}/{n}' for k,n in [('reference','reference.png'),('a','A.png'),('b','B.png')]}})
    template=(ROOT/'analysis/disagreement_template.html').read_text()
    (ROOT/'reports/disagreement_review.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')))
    print('Local disagreement review ready; no human verification supplied.')


if __name__=='__main__':main()
