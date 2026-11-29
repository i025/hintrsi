import bpy, sys, json
from mathutils import Vector
sys.path.insert(0, '/app/library')
from spatial import project_points
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
bpy.ops.object.camera_add(location=(4,-6,4)); c=bpy.context.object; s.camera=c
c.rotation_euler=(Vector((0,0,0))-c.location).to_track_quat('-Z','Y').to_euler(); c.data.type='PERSP'; c.data.lens=35
s.render.resolution_x=640;s.render.resolution_y=360
bpy.context.view_layer.update()
pts=[(-1,0,0),(1,0,0),(0,1,1)]
a=project_points(s,c,pts)
c.data.lens=50;bpy.context.view_layer.update(); b=project_points(s,c,pts)
c.data.lens=35;bpy.context.view_layer.update(); d=project_points(s,c,[pts[0],(1.5,0,0),pts[2]])
print('EXPERIMENT',json.dumps({'baseline':a,'lens':b,'layout':d}))
