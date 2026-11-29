"""Reuse two existing development GT scenes; make new controlled image pairs."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path('/srv/lab-disks/disk2/users/xymo/scene-rsi/experiments/autonomous_research_20261128/human_alignment')
BLENDER='/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64/blender'


def main():
    index=json.loads((SOURCE/'source_object_index.json').read_text())
    definitions=[]
    for scene_name,purpose in [('office','development'),('bedroom','check')]:
        selected=next(row for row in index if row['source_scene'].startswith(scene_name+'_'))
        source=SOURCE/'sources'/scene_name/'base'
        full=ROOT/'mechanisms/states'/scene_name/'full_base';full.mkdir(parents=True,exist_ok=True)
        for name in ['scene.blend','render.png']:shutil.copyfile(source/name,full/name)
        for variant,remove,shift in [('full_shift',False,True),('missing_base',True,False),('missing_shift',True,True)]:
            output=ROOT/'mechanisms/states'/scene_name/variant
            config={'source':str(source/'scene.blend'),'source_scene':selected['source_scene'],'target_object':selected['selected_object'],
                    'output':str(output),'remove_object':remove,'shift_camera':shift,'purpose':purpose}
            path=ROOT/'mechanisms/configs'/f'{scene_name}-{variant}.json';path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(config,indent=2));definitions.append(path)
    def render(path):
        c=json.loads(path.read_text());output=Path(c['output'])
        if (output/'intervention.json').exists():print('REUSE',output,flush=True);return
        output.mkdir(parents=True,exist_ok=True)
        environment=dict(os.environ,CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='4')
        with (output/'blender.log').open('w') as log:
            result=subprocess.run(['taskset','-c','96,97,98,99','nice','-n','15',BLENDER,'-b',c['source'],'-t','4','--python',str(ROOT/'analysis/render_mechanism.py'),'--',str(path)],env=environment,stdout=log,stderr=subprocess.STDOUT)
        if result.returncode!=0 or not (output/'render.png').exists():raise RuntimeError('Actual mechanism render failed: '+str(output))
        print('RENDERED',output,flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(render,definitions))
    pairs=[]
    for scene_name,purpose in [('office','development'),('bedroom','check')]:
        # E2/E4 restore an actual source object. Completeness is a technical constraint, not global aesthetics.
        for number,(kind,a,b) in enumerate([('E1','full_base','full_shift'),('E2','missing_base','full_base'),('E3','full_shift','missing_base'),('E4','missing_base','full_shift')],1):
            ident=('MD' if purpose=='development' else 'MC')+str(number).zfill(2)
            seed=ROOT/'mechanisms/blind_inputs'/ident;seed.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(SOURCE/'sources'/scene_name/'reference.png',seed/'reference.png')
            for variant,name in [(a,'A.png'),(b,'B.png')]:shutil.copyfile(ROOT/'mechanisms/states'/scene_name/variant/'render.png',seed/name)
            pairs.append({'id':ident,'purpose':purpose,'type':kind,'a_state':a,'b_state':b,'source_scene':scene_name,
                'camera_changed':('shift' in a)!=('shift' in b),'scene_changed':('missing' in a)!=('missing' in b),
                'object_completeness_change':'unchanged' if kind=='E1' else ('removed' if kind=='E3' else 'restored'),
                'camera_pose_match_change':'worse' if kind in ['E1','E4'] else ('better' if kind=='E3' else 'unchanged'),
                'human_preference':None,'actual_student_transition':False})
    (ROOT/'private/mechanism_truth.json').write_text(json.dumps(pairs,ensure_ascii=False,indent=2))
    (ROOT/'configs/mechanism_inputs.json').write_text(json.dumps([{'id':x['id'],'purpose':x['purpose']} for x in pairs],indent=2))
    print('Eight controlled pairs ready. No independent human source scene used.')


if __name__=='__main__':main()
