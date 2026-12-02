import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/scene.blend')
s=bpy.context.scene; dg=bpy.context.evaluated_depsgraph_get()
for name in ['Desk top 0 0','Desk top 0 1','Desk top 0 2']:
 o=bpy.data.objects[name];e=o.evaluated_get(dg);v=[e.matrix_world@p.co for p in e.data.vertices];print(name,[(min(p[i] for p in v),max(p[i] for p in v)) for i in range(3)])
print('Camera',s.camera.location[:],s.camera.rotation_euler[:])
# Close diagnostic only; saved official scene remains unchanged.
o=bpy.data.objects['Desk top 0 0']; target=o.location+Vector((1.5,0,0))
s.camera.location=target+Vector((0,-2,2));s.camera.rotation_euler=(target-s.camera.location).to_track_quat('-Z','Y').to_euler();s.camera.data.type='ORTHO';s.camera.data.ortho_scale=2
s.render.filepath='/app/junction.png';bpy.ops.render.render(write_still=True)
