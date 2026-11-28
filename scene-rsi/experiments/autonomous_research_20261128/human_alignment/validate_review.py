"""Validate final offline annotation packaging without creating human labels."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
html=(HERE/'review/index.html').read_text()
cases=json.loads(re.search(r'const CASES = (.*);',html).group(1))
private=json.loads((HERE/'private_mapping.json').read_text())
by_id={item['id']:item for item in private}
assert len(cases)==len(private)
assert len(set(item['id'] for item in cases))==len(cases)
scene_splits={}
for c in cases:
    item=by_id[c['id']]
    scene_splits.setdefault(item['source_scene'],set()).add(c['split'])
    assert c['split']==item['split'] and c['objective']==item['objective']
    assert 'reference' in c if c['objective']=='fidelity' else 'reference' not in c
    for key in ('a','b'):
        assert (HERE/'review'/c[key]).is_file()
    if 'reference' in c: assert (HERE/'review'/c['reference']).is_file()
assert all(len(splits)==1 for splits in scene_splits.values())
assert json.loads((HERE/'empty_annotations.json').read_text())['annotations']=={}
assert all(token not in html for token in ['a_variant','b_variant','source_scene','delta_degrees','delta_x'])
# Test future split filtering with clearly synthetic temporary labels only.
with tempfile.TemporaryDirectory(prefix='human-alignment-engineering-') as directory:
    root=Path(directory)
    dev=next(item for item in cases if item['split']=='development')
    independent=next(item for item in cases if item['split']=='independent')
    export={'schema_version':1,'annotation_kind':'human','annotations':{dev['id']:{'preference':'A','reason':'SYNTHETIC ENGINEERING TEST ONLY'}, independent['id']:{'preference':'B','reason':'SYNTHETIC ENGINEERING TEST ONLY'}}}
    path=root/'synthetic.json';path.write_text(json.dumps(export))
    for split,expected in [('development',dev),('independent',independent)]:
        out=root/(split+'.json')
        subprocess.run([sys.executable,str(HERE/'prepare_alignment.py'),'--input',str(path),'--split',split,'--output',str(out)],check=True,capture_output=True)
        rows=json.loads(out.read_text())['cases']
        assert len(rows)==1 and rows[0]['case_id']==expected['id']
        assert all(Path(item).is_file() for item in rows[0]['anonymized_images'].values())
result={'type':'offline_engineering_test_not_human_annotations','cases':len(cases),'scene_split':{scene:next(iter(split)) for scene,split in scene_splits.items()},'conditions':{split:{obj:sum(c['split']==split and c['objective']==obj for c in cases) for obj in ('fidelity','plausibility')} for split in ('development','independent')},'all_anonymous_images_exist':True,'split_by_scene':True,'empty_human_annotations':True,'source_labels_not_in_page':True,'synthetic_future_input_split_filter':True}
(HERE/'review_validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
