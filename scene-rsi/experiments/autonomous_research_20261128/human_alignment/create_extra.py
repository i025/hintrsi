"""Extend successful evaluation stimuli with the opposite, smaller perturbations."""
import json
from pathlib import Path
import subprocess
import time
from create_samples_config import SCENES, BLENDER

HERE = Path(__file__).resolve().parent
manifest = []
for category, source, obj, split in SCENES:
    for name, params in [('position_subtle', {'kind':'position','delta_x':-0.12}), ('orientation_reverse', {'kind':'orientation','delta_degrees':-20})]:
        out = HERE/'sources'/category/name
        out.mkdir(parents=True,exist_ok=True)
        args={'source_blend':str(source/'scene.blend'),'source_reference':str(source/'color.png'),'scene':source.name,'split':split,'object':obj,'variant':name,'output':str(out),**params}
        config=out/'config.json'
        config.write_text(json.dumps(args,indent=2)+'\n')
        cmd=['nice','-n','10',BLENDER,'-b',str(source/'scene.blend'),'-t','2','--python',str(HERE/'render_variant.py'),'--',str(config)]
        start=time.monotonic()
        with (out/'blender.log').open('w') as f:
            process=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
        entry={'scene':source.name,'split':split,'variant':name,'status':process.returncode,'wall_seconds':round(time.monotonic()-start,2),'output':str(out),'command':cmd}
        manifest.append(entry)
        (HERE/'extra_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        print(json.dumps(entry),flush=True)
