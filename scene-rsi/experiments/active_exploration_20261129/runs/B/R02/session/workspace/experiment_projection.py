import bpy, sys, json
from mathutils import Vector
sys.path.insert(0, '/app/library')
from spatial import project_points
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.resolution_x=640; s.render.resolution_y=360; s.render.resolution_percentage=100
bpy.ops.object.camera_add(location=(4,-6,4)); cam=bpy.context.object; s.camera=cam
cam.rotation_euler=(Vector((0,0,0))-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.lens=35
bpy.context.view_layer.update()
fixed=[(-1,0,0),(1,0,0),(0,1,1)]; moving=(0,-1,0.5)
target=project_points(s,cam,fixed+[moving]); baseline=project_points(s,cam,fixed+[(1,-1,.5)])
cam.data.lens=45; bpy.context.view_layer.update(); camera_only=project_points(s,cam,fixed+[(1,-1,.5)])
def err(a,b): return [round(((x['x']-y['x'])**2+(x['y']-y['y'])**2)**.5,5) for x,y in zip(a,b)]
print('RESULT',json.dumps({'baseline':err(baseline,target),'camera_only':err(camera_only,target),'layout_only':err(project_points(s,cam,fixed+[moving]),target),'note':'layout_only still uses changed lens; reset below'}))
cam.data.lens=35; bpy.context.view_layer.update(); print('RESET_LAYOUT',json.dumps(err(project_points(s,cam,fixed+[moving]),target)))
