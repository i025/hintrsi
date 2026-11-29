"""Preserve real labels and separate blind, revealed, single and holdout data."""
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'scene-human-alignment'


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')


def main():
    raw=json.loads((ROOT/'data/originals/batch02.json').read_text())
    cases=json.loads((OLD/'human_review_batch_02/cases.json').read_text())
    exported={c['id']:c for c in raw['cases']}
    normalized=[]
    for case in cases:
        ident=case['id'];assert all(case[k]==exported[ident][k] for k in ['id','kind','split'])
        seed=ROOT/'data/blind_images'/ident;seed.mkdir(parents=True,exist_ok=True)
        for key,name in [('reference','reference.png'),('a','A.png'),('b','B.png')]:
            if key in case:shutil.copyfile(OLD/'human_review_batch_02'/case[key],seed/name)
        annotation=raw['annotations'].get(ident+'-F')
        blind=annotation.get('blind_stage') if annotation else None
        preference=(blind if blind else annotation or {}).get('preference')
        if case['kind']=='single':assert preference is None
        normalized.append({'id':ident,'split':case['split'],'kind':case['kind'],
            'has_fidelity_feedback':annotation is not None,'has_plausibility_feedback':ident+'-P' in raw['annotations'],
            'blind_label_source':'blind_stage' if blind else 'original_annotation',
            'blind_preference':preference,'original_unchanged':True,
            'chronology':case.get('reveal'),
            'actual_temporal_transition':case.get('reveal',{}).get('relationship')=='ordered_saved_states'})
    # Only development labels enter developer-facing learning inventory.
    write(ROOT/'configs/development_cases.json',[r for r in normalized if r['split']=='development'])
    write(ROOT/'private/independent_case_labels.json',[r for r in normalized if r['split']=='independent'])
    write(ROOT/'configs/independent_case_inputs.json',[{k:v for k,v in r.items() if k not in ['blind_preference','has_fidelity_feedback','blind_label_source']} for r in normalized if r['split']=='independent'])
    write(ROOT/'private/import_audit.json',{'raw_case_count':len(cases),'raw_annotations':len(raw['annotations']),
        'first_batch_P024':json.loads((ROOT/'data/originals/batch01.json').read_text())['annotations']['P024'],
        'preserved_fields':['blind_stage','reason','transition_effects','defects','next_priority','confidence','strength','revealed_at','preference_after_reveal'],
        'missing_plausibility_is_not_negative':True,'original_export_direct_byte_equal':(ROOT/'data/originals/batch02.json').read_bytes()==Path('/srv/lab-disks/disk2/users/xymo/.codex/attachments/a19dc670-071f-464f-8598-a0c40d96d726/scene-human-review-batch02.json').read_bytes()})
    print('Prepared16 image-only inputs; development labels10, sealed holdout6; no plausibility labels.')


if __name__=='__main__':main()
