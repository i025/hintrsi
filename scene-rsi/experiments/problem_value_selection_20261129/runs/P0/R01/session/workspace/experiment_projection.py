import bpy, sys, json
from mathutils import Vector
sys.path.insert(0, '/app/library')
from spatial import project_points
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
bpy.ops.object.camera_add(location=(0,-8,4))
cam=bpy.context.object; cam.rotation_euler=(Vector((0,0,1))-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.lens=35
scene=bpy.context.scene; scene.camera=cam
scene.render.resolution_x=640; scene.render.resolution_y=360; scene.render.resolution_percentage=100
bpy.context.view_layer.update()
pts=[(-2,0,0),(2,0,0),(0,0,3),(-1,-1,1),(1,-1,1)]
def calc():
 bpy.context.view_layer.update(); return [(round(x['x'],4),round(x['y'],4)) for x in project_points(scene,cam,pts)]
base=calc(); cam.data.lens=45; lens=calc(); cam.data.lens=35; pts[3]=(-0.5,-1,1); obj=calc()
print('PROJECTION_EXPERIMENT',json.dumps({'baseline':base,'lens45':lens,'object_move':obj}))
