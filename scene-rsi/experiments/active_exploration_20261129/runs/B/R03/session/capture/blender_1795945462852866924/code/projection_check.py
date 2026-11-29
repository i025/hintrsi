import bpy, sys, json
from mathutils import Vector
sys.path.insert(0, '/app/library')
from spatial import project_points
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
bpy.ops.object.camera_add(location=(0,-8,4)); c=bpy.context.object; s.camera=c
c.rotation_euler=(Vector((0,0,1))-c.location).to_track_quat('-Z','Y').to_euler(); c.data.lens=35
s.render.resolution_x=640; s.render.resolution_y=480
bpy.context.view_layer.update()
points=[(-1,0,0),(1,0,0),(0,0,2),(1,2,1)]
target=project_points(s,c,points)
c.data.lens=28; bpy.context.view_layer.update(); baseline=project_points(s,c,points)
c.data.lens=35; bpy.context.view_layer.update(); camera=project_points(s,c,points)
changed=points[:-1]+[(2,2,1)]
layout=project_points(s,c,changed)
def errs(a,b): return [round(((x['x']-y['x'])**2+(x['y']-y['y'])**2)**.5,6) for x,y in zip(a,b)]
print('RESULT',json.dumps({'baseline_to_target':errs(baseline,target),'camera_to_target':errs(camera,target),'layout_to_target':errs(layout,target),'layout_to_camera':errs(layout,camera)}))
