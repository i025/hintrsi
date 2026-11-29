"""Open actual saved Student states; no reconstruction repair or advice."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
from reviews import ROOT,read,write,pilot_initials

BLENDER='/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64/blender'

def execute(config):
    out=Path(config['output']);out.mkdir(parents=True,exist_ok=True)
    file=out/'inspection_config.json';write(file,config)
    with (out/'blender.log').open('w') as log:
        result=subprocess.run(['taskset','-c','96,97,98,99','nice','-n','15',BLENDER,'-b',config['scene'],'-t','4','--python',str(ROOT/'analysis/inspect_scene.py'),'--',str(file)],
            stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='4'))
    write(out/'inspection_result.json',{'exit_code':result.returncode,'state_available':(out/'state.json').exists(),'unified_render_available':(out/'unified.png').exists()})
    print(Path(config['output']).name,'inspection exit',result.returncode,flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--initial',action='store_true');p.add_argument('--manifest');a=p.parse_args();jobs=[]
    initial_rows=read(a.manifest) if a.manifest else read(ROOT/'configs/pilot_initial_states.json')
    for row in initial_rows:
        base=ROOT/'pilot/assessment'/row['id']/'initial'
        if a.initial:
            jobs.append({'scene':row['scene'],'output':str(base)});continue
        initial=read(base/'state.json');assert initial,'Inspect original state first.'
        for condition in ['S0','S1','S2','S3']:
            folder=ROOT/'pilot/students'/f'pilot-student-{row["id"]}-{condition}'
            path=folder/'workspace/scene.blend';out=ROOT/'pilot/assessment'/row['id']/condition
            if path.exists():jobs.append({'scene':str(path),'output':str(out),'unified_camera':str(base/'state.json')})
            else:write(out/'unavailable.json',{'reason':'No actual final scene.blend available; no substitute scene generated.'})
    with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(execute,jobs))
    if not a.initial:
        comparisons=[]
        for row in pilot_initials():
            before=read(ROOT/'pilot/assessment'/row['id']/'initial/state.json')
            for condition in ['S0','S1','S2','S3']:
                after=read(ROOT/'pilot/assessment'/row['id']/condition/'state.json')
                if not after:continue
                b={x['name']:x for x in before['objects']};f={x['name']:x for x in after['objects']}
                changed=[k for k in b.keys()&f.keys() if b[k]!=f[k]]
                comparisons.append({'scene':row['id'],'condition':condition,'added_objects':sorted(f.keys()-b.keys()),'removed_objects':sorted(b.keys()-f.keys()),
                    'changed_geometry_objects':[k for k in changed if f[k]['type'] not in ['CAMERA','LIGHT']],
                    'changed_lights':[k for k in changed if f[k]['type']=='LIGHT'],'camera_changed':before['camera']!=after['camera'],
                    'world_lighting_changed':before.get('world')!=after.get('world'),'color_management_changed':before.get('color_management')!=after.get('color_management'),
                    'materials_changed':before['materials']!=after['materials'],'object_count_before':len(b),'object_count_after':len(f),
                    'interpretation':'Object names can change during rebuild; counts and changes are implementation facts, not semantic quality. No automatic human improvement label.'})
        write(ROOT/'analysis/pilot_state_changes.json',comparisons)

if __name__=='__main__':main()
