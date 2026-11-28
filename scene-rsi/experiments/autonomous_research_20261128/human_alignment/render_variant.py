"""Generate a controlled evaluation-only scene copy and CPU render from an existing GT."""
import bpy
import json
import math
import sys
from pathlib import Path

args = json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text())
out = Path(args['output'])
out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
obj = bpy.data.objects[args['object']]
before = {'location': list(obj.location), 'rotation_euler': list(obj.rotation_euler), 'scale': list(obj.scale)}
kind = args['kind']
if kind == 'position':
    obj.location.x += args['delta_x']
elif kind == 'orientation':
    obj.rotation_euler.z += math.radians(args['delta_degrees'])
elif kind == 'material':
    # Change material of the selected object only, preserving its geometry and all other objects.
    material = bpy.data.materials.new('controlled_evaluation_material')
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*args['rgb'], 1.0)
    bsdf.inputs['Roughness'].default_value = args['roughness']
    for slot in obj.material_slots:
        slot.link = 'OBJECT'
        slot.material = material
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x = 640
scene.render.resolution_y = 360
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = str(out / 'render.png')
# Save a distinct copy; never write to source GT.
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'scene.blend'))
bpy.ops.render.render(write_still=True)
metadata = dict(args)
metadata['before'] = before
metadata['after'] = {'location': list(obj.location), 'rotation_euler': list(obj.rotation_euler), 'scale': list(obj.scale)}
metadata['settings'] = {'engine':'CYCLES', 'device':'CPU', 'samples':24, 'resolution':[640,360], 'denoising':True}
(out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
