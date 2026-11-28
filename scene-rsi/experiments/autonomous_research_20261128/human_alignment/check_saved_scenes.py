import json
from pathlib import Path
import subprocess
HERE=Path(__file__).resolve().parent
BLENDER='/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64/blender'
result=[]
for row in json.loads((HERE/'render_manifest.json').read_text()):
    scene=Path(row['output'])/'scene.blend'
    if not scene.exists():
        result.append({'scene':str(scene),'opened':False,'reason':'missing'})
        continue
    run=subprocess.run(['nice','-n','10',BLENDER,'-b',str(scene),'-t','1','--python-exit-code','1','--python',str(HERE/'check_saved_scene.py')],text=True,capture_output=True)
    entries=[line.split('CHECK_SCENE_JSON ',1)[1] for line in run.stdout.splitlines() if 'CHECK_SCENE_JSON ' in line]
    result.append({'scene':str(scene),'opened':run.returncode==0 and bool(entries),'exit_code':run.returncode,'extracted':json.loads(entries[-1]) if entries else None,'stderr':run.stderr})
(HERE/'saved_scene_checks.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'count':len(result),'opened':sum(row['opened'] for row in result),'missing_image_resources':sum(sum(not item['exists'] for item in row['extracted']['external_images']) for row in result if row['extracted'])},indent=2))
