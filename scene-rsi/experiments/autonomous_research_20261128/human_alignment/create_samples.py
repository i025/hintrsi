"""Render independent source scenes; this generates annotation stimuli, not student capabilities."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
DATA = Path('/srv/lab-disks/disk2/users/xymo/scene-rsi/data/evaluation_gt')
BLENDER = '/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64/blender'
SCENES = [
    ('office', 'office_s1210607561', 'SwivelChairFactory(7509953).spawn_asset(7484812)', 'development'),
    ('bedroom', 'bedroom_s1379154150', 'SingleCabinetFactory(335132).spawn_asset(4690971)', 'development'),
    ('kitchen', 'kitchen_s1075679984', 'OvenFactory(5727484).spawn_asset(7963740)', 'independent'),
]
VARIANTS = [
    ('base', {'kind':'base'}),
    ('position', {'kind':'position', 'delta_x':0.32}),
    ('orientation', {'kind':'orientation', 'delta_degrees':35}),
    ('material', {'kind':'material', 'rgb':[0.25, 0.09, 0.035], 'roughness':0.8}),
]
manifest = json.loads((HERE/'render_manifest.json').read_text()) if (HERE/'render_manifest.json').exists() else []
finished = {(row['scene'],row['variant']) for row in manifest if row['status'] == 0}
for category, name, obj, split in SCENES:
    source = DATA / category / name
    folder = HERE / 'sources' / category
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / 'color.png', folder / 'reference.png')
    for variant, parameters in VARIANTS:
        if (name,variant) in finished:
            continue
        out = folder / variant
        out.mkdir(exist_ok=True)
        args = {'source_blend':str(source / 'scene.blend'), 'source_reference':str(source / 'color.png'), 'scene':name, 'split':split, 'object':obj, 'variant':variant, 'output':str(out), **parameters}
        config = out / 'config.json'
        config.write_text(json.dumps(args, indent=2) + '\n')
        command = ['nice','-n','10',BLENDER,'-b',str(source / 'scene.blend'),'-t','2','--python',str(HERE/'render_variant.py'),'--',str(config)]
        started = time.monotonic()
        with (out/'blender.log').open('w') as log:
            proc = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        record = {'scene':name,'split':split,'variant':variant,'status':proc.returncode,'wall_seconds':round(time.monotonic()-started,2),'output':str(out),'command':command}
        manifest.append(record)
        (HERE/'render_manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        print(json.dumps(record), flush=True)
