"""Check actual delivered evidence references, counts and unchanged label copies."""
import ast
from collections import Counter
from pathlib import Path
from common import ROOT,V2,read,write

def main():
    for p in (ROOT/'analysis').glob('*.py'):ast.parse(p.read_text(),filename=str(p))
    humans=read(ROOT/'private/human_defect_units.json');matrix=read(ROOT/'private/human_teacher_matrix.json')
    outputs={x['output_id']:x for x in read(ROOT/'private/teacher_outputs.json')};teacher={x['id']:x for x in read(ROOT/'private/teacher_defect_units.json')}
    assert len(humans)==81 and len({u['id'] for u in humans})==81
    assert all(u['quote_verified'] for u in humans)
    assert len(matrix)==81*9*2
    assert not any(r['human_confirmed'] for r in matrix)
    for row in matrix:
        assert all(t in teacher for t in row['teacher_unit_ids'])
        if row['output_id']:assert outputs[row['output_id']]['available']
    for name in ['batch01.json','batch02.json']:assert (ROOT/'data/originals'/name).read_bytes()==(V2/'data/originals'/name).read_bytes()
    page=read(ROOT/'human_attention_review/review_data.json');assert page['human_answers']=={}
    assert len(page['tasks'])==1268 and sum(t['quick_queue'] for t in page['tasks'])==48
    assert all('condition' not in t and 'actual_source' not in t for t in page['tasks'])
    for c in page['cases']:
        for path in c['images'].values():assert (ROOT/'human_attention_review'/path).exists()
    assert not (ROOT/'runs').exists() and not (ROOT/'sdk').exists()
    result={'source_syntax_ok':True,'human_quote_references_ok':81,'matrix_reference_rows_ok':len(matrix),
            'original_annotation_copies_byte_equal':True,'human_confirmed_matches':0,'page_answers_empty':True,
            'page_teacher_identity_fields_absent':True,'page_assets_exist':True,'experimental_models_or_blender_started':False,
            'new_experimental_model_calls':0,'checks_use_no_hashes':True}
    write(ROOT/'results/artifact_checks.json',result);print(result)

if __name__=='__main__':main()
