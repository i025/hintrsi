"""Build a self-contained offline review page from successfully rendered variants."""
import json
from pathlib import Path
import random
import shutil

HERE = Path(__file__).resolve().parent
public = HERE / 'review'
assets = public / 'assets'
assets.mkdir(parents=True, exist_ok=True)
for previous in assets.glob('*.png'):
    previous.unlink()
manifest = json.loads((HERE / 'render_manifest.json').read_text())
valid = {(row['scene'], row['variant']): row for row in manifest if row['status'] == 0 and (Path(row['output']) / 'render.png').exists()}
source_splits = {'office_s1210607561':'development','bedroom_s1379154150':'development','kitchen_s1075679984':'independent'}
comparisons = [('base','position'),('base','orientation'),('base','material'),('position','orientation'),('base','position_subtle'),('orientation','orientation_reverse')]
rng = random.Random(872621)
entries = []
for scene, split in source_splits.items():
    for left, right in comparisons:
        if (scene,left) in valid and (scene,right) in valid:
            for objective in ('fidelity','plausibility'):
                entries.append((scene,split,left,right,objective))
rng.shuffle(entries)
cases = []
private = []
asset_names = {}
for i, (scene, split, left, right, objective) in enumerate(entries, 1):
    if rng.randrange(2): left,right=right,left
    case_id=f'P{i:03d}'
    case={'id':case_id,'split':split,'objective':objective}
    paths={'a':Path(valid[(scene,left)]['output'])/'render.png','b':Path(valid[(scene,right)]['output'])/'render.png'}
    if objective == 'fidelity':
        paths['reference']=Path(valid[(scene,left)]['output']).parent/'reference.png'
    for key,source in paths.items():
        if source not in asset_names:
            target=assets/f'image-{len(asset_names)+1:03d}.png'
            shutil.copyfile(source,target)
            asset_names[source]=target.name
        case[key]=f'assets/{asset_names[source]}'
    cases.append(case)
    private.append({'id':case_id,'split':split,'objective':objective,'source_scene':scene,'a_variant':left,'b_variant':right,'sources':{key:str(value) for key,value in paths.items()}})
(public/'cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n')
(public/'index.html').write_text((HERE/'review_template.html').read_text().replace('__CASES__',json.dumps(cases,ensure_ascii=False)))
(HERE/'private_mapping.json').write_text(json.dumps(private,ensure_ascii=False,indent=2)+'\n')
(HERE/'empty_annotations.json').write_text(json.dumps({'schema_version':1,'annotation_kind':'human','reviewer':'','annotations':{}},indent=2)+'\n')
print(json.dumps({'cases':len(cases),'scenes':sorted({x['source_scene'] for x in private}),'page':str(public/'index.html')},indent=2))
