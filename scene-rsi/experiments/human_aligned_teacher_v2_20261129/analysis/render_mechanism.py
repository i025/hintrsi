"""Blender-side controlled interventions; labels are technical facts, not preferences."""
import bpy
import json
from pathlib import Path
import sys
from mathutils import Vector

config=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text())
out=Path(config['output']);out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
target=bpy.data.objects[config['target_object']]
camera=scene.camera


def state():
    return {'camera':{'name':camera.name,'matrix_world':[list(row) for row in camera.matrix_world],'lens':camera.data.lens},
        'objects':[{'name':obj.name,'type':obj.type,'matrix_world':[list(row) for row in obj.matrix_world],
                    'hide_render':obj.hide_render,'materials':[slot.material.name if slot.material else None for slot in obj.material_slots],
                    'vertices':len(obj.data.vertices) if obj.type=='MESH' else None}
                   for obj in sorted(scene.objects,key=lambda o:o.name) if obj.type!='CAMERA']}

before=state()
if config['remove_object']:bpy.data.objects.remove(target,do_unlink=True)
if config['shift_camera']:
    # Camera-relative translation with unchanged rotation, in the known source coordinate frame.
    camera.location+=camera.matrix_world.to_quaternion()@Vector((0.26,0.10,0.0))
bpy.context.view_layer.update()
after=state()
scene.render.engine='CYCLES';scene.cycles.device='CPU'
scene.render.threads_mode='FIXED';scene.render.threads=4
scene.render.filepath=str(out/'render.png')
bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'))
bpy.ops.render.render(write_still=True)
(out/'intervention.json').write_text(json.dumps({'config':config,'before':before,'after':after,
    'camera_changed':before['camera']!=after['camera'],'scene_changed':before['objects']!=after['objects'],
    'preference_label':None,'object_completeness_label':'removed existing visible object' if config['remove_object'] else 'unchanged',
    'camera_matching_basis':'Unshifted camera is the source GT camera for the supplied reference in the identical scene coordinate frame. Translation error0 versus sqrt(0.26^2+0.10^2). This is pose agreement, not a human preference or general quality score.'},ensure_ascii=False,indent=2))
