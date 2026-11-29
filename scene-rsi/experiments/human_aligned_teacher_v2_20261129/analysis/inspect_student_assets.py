"""Blender-side inspection of existing Student states before trajectory-only mounting."""
import bpy
import json
from pathlib import Path
import sys

config=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text())
references=[Path(p).read_bytes() for p in config['development_references']]
rows=[]
for name in config['states']:
    path=Path(name)
    try:
        bpy.ops.wm.open_mainfile(filepath=str(path))
        images=[];suspect=False
        for im in bpy.data.images:
            if im.type in ['RENDER_RESULT','COMPOSITING']:continue
            embedded=bool(im.packed_file)
            reference_named='reference' in im.filepath.lower()
            same_reference=embedded and any(bytes(im.packed_file.data)==data for data in references)
            suspect=suspect or reference_named or same_reference
            images.append({'name':im.name,'filepath':im.filepath,'packed':embedded,'reference_named':reference_named,'packed_bytes_equal_reference':same_reference})
        rows.append({'state':str(path),'opened':True,'reference_image_suspected':suspect,'images':images,
                     'objects':len(bpy.context.scene.objects)})
    except Exception as error:rows.append({'state':str(path),'opened':False,'error':str(error),'reference_image_suspected':None})
Path(config['output']).write_text(json.dumps(rows,ensure_ascii=False,indent=2))
