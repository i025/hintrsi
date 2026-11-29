"""Small real Blender functional/failure checks, not an aesthetic benchmark."""
import json
import math
from pathlib import Path
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluator.environment import ROOT,PYTHON,BLENDER
from evaluator.tools import execute,write
from evaluator.schema import SCHEMA,empty,validate
from evaluator import evaluate

def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--name',default='tool_test');args=parser.parse_args()
    out=ROOT/'acceptance'/args.name;out.mkdir(parents=True)
    fixture=out/'inputs';argv=['taskset','-c','100,101,102,103','nice','-n','15',BLENDER+'/blender','-b','--threads','4','--python',str(ROOT/'acceptance/create_fixture.py'),'--',str(fixture)]
    with (out/'create_fixture.log').open('wb') as log:subprocess.run(argv,stdout=log,stderr=subprocess.STDOUT,check=True)
    original=(fixture/'fixture.blend').read_bytes();ctx={'workspace':str(out/'workspace'),'student_blend':str(fixture/'fixture.blend'),
        'blender':BLENDER+'/blender','tool_timeout_seconds':60,'max_extra_views':4,'render_max_dimension':128}
    checks=[];records=[]
    def run(op,args,c=None):
        r=execute(op,args,c or ctx);records.append(r);return r
    s=run('inspect_scene',{})['result'];assert s['status']=='ok' and s['total_instances']>=1
    ids={o['name']:o['id'] for o in s['objects']};a=ids['TransformedMesh'];b=ids['SeparatedMesh']
    checks.append({'check':'scene objects/collections/instancing/visibility','passed':True})
    o=run('inspect_object',{'object_id':a})['result']['objects'][0]
    assert o['geometry']['vertices']>8 and abs(o['transformed_local_axis_lengths'][0]-4)<.001
    assert abs(o['world_axis_bbox']['extent'][0]-o['transformed_local_axis_lengths'][0])>.1
    ins=run('inspect_object',{'object_id':s['instances'][0]['id']});assert ins['status']=='ok'
    checks.append({'check':'rotated scaled evaluated modifier geometry and instance','passed':True})
    m=run('inspect_material',{'object_id':a});assert m['status']=='partial' and m['result']['missing_resources']
    assert any(n['type']=='ShaderNodeTexNoise' for mat in m['result']['materials'] for n in mat['nodes'])
    checks.append({'check':'procedural shader plus explicit missing image resource','passed':True})
    rel=run('measure_relation',{'object_a':a,'object_b':b});assert rel['status']=='ok' and rel['result']['bbox_separation_lower_bound']>0 and rel['result']['surface_distance']['status']=='unsupported'
    checks.append({'check':'world bounds/origin relation; no fake exact surface/semantic claim','passed':True})
    for operation,args in [('render_view',{'view':'original'}),('render_view',{'view':'top'}),('render_view',{'view':'side'}),('render_closeup',{'object_ids':[a],'isolate':True})]:
        r=run(operation,args);assert r['status']=='ok' and Path(r['image_path']).is_file(),r['result']
    checks.append({'check':'actual original/top/side/material closeup render; explicit isolation','passed':True})
    assert run('render_view',{'view':'overall'})['status']=='budget_exhausted'
    assert run('inspect_object',{'object_id':'O9999'})['status']=='unknown'
    assert run('inspect_scene',{},dict(ctx,student_blend=str(fixture/'absent.blend')))['status']=='failed'
    assert run('render_view',{'view':'original'},dict(ctx,workspace=str(out/'render_failure'),student_blend=str(fixture/'no_camera.blend')))['status']=='failed'
    assert run('inspect_scene',{},dict(ctx,tool_timeout_seconds=.001))['status']=='timeout'
    assert run('inspect_scene',{},dict(ctx,deadline=time.time()-1))['status']=='budget_exhausted'
    checks.append({'check':'missing blend/unknown object/render failure/real process timeout/view and wall budgets','passed':True})
    bad=empty('bad','J-test','complete','test');bad['schema_version']='invalid'
    assert validate(bad,[],out)
    bad=empty('bad','J-test','complete','test');bad['main_defects']=[{'id':'D1','object_ids':[],'object_description':'synthetic','relation':None,'problem':'test','expected_state':None,'severity':'unknown','priority':None,'importance_reason':'test','confidence':0,'visibility_scope':'main_view','evidence_ids':['NOT_REAL'],'possible_causes':[],'uncertainty':'test'}]
    assert any('Nonexistent evidence' in e for e in validate(bad,[],out))
    checks.append({'check':'invalid model-output schema and nonexistent evidence explicitly rejected (deterministic malformed-output test)','passed':True})
    (out/'reference.png').write_bytes(Path(records[5]['image_path']).read_bytes())
    missing=evaluate(out/'reference.png',fixture/'absent.blend',ROOT/'capabilities/J-0.1',out/'missing_input_evaluation')
    expired=evaluate(out/'reference.png',fixture/'fixture.blend',ROOT/'capabilities/J-0.1',out/'expired_evaluation',{'seconds':0})
    assert missing['status']=='failed' and expired['status']=='failed'
    checks.append({'check':'Python evaluator missing input and deadline create explicit failed contract, never empty success','passed':True})
    assert original==(fixture/'fixture.blend').read_bytes()
    checks.append({'check':'input blend byte-for-byte unchanged (direct comparison, no hashes)','passed':True})
    write(ROOT/'schemas/feedback.schema.json',SCHEMA)
    result={'status':'passed','checks':checks,'real_blender_tool_calls':len(records),'model_calls':0,'synthetic_fixtures_are_not_human_labels':True,'all_evidence_paths_exist':all(all((Path(r['result_path']).parents[2]/f).exists() for f in r['files']) for r in records)}
    assert result['all_evidence_paths_exist'];write(out/'results.json',result);print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':main()
