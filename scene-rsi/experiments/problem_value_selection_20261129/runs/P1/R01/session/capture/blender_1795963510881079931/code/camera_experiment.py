import bpy, math, json, sys
from mathutils import Vector
sys.path.insert(0, '/app/library')
from spatial import project_points
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.render.resolution_x=640; s.render.resolution_y=360; s.render.resolution_percentage=100
bpy.ops.object.camera_add(location=(4,-7,4)); cam=bpy.context.object
cam.rotation_euler=(Vector((0,0,1))-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.lens=35; s.camera=cam
points=[(-2,1,0),(-2,1,3),(2,1,0),(2,1,3),(-.7,0,0),(-.7,0,1),(1,-1,0),(1,-1,1)]
bpy.context.view_layer.update()
def projected(ps):
 return [(p['x'],p['y']) for p in project_points(s,cam,ps)]
target=projected(points)
def errors(ps):
 p=projected(ps); return [round(math.dist(a,b),5) for a,b in zip(p,target)]
cam.data.lens=28; bpy.context.view_layer.update(); camera_only=errors(points)
perturbed=points[:6]+[(1.7,-1,0),(1.7,-1,1)]
combined=errors(perturbed)
cam.data.lens=35; bpy.context.view_layer.update(); layout_only=errors(perturbed)
print('RESULT '+json.dumps({'camera_only':camera_only,'camera_and_layout':combined,'layout_only':layout_only,'interpretation':'camera restoration leaves localized object residual; layout restoration also removes it in this constructed case'}))
