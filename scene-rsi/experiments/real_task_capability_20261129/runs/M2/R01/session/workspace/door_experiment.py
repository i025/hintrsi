import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/scene.blend')
s=bpy.context.scene
# Isolate the solid wall behind the apparent doorway while keeping all else unchanged.
s.render.filepath='/app/door_wall_hidden.png'
bpy.data.objects['back wall'].hide_render=True
bpy.ops.render.render(write_still=True)
# Replace the simulated doorway and solid wall with wall sections and an actual aperture.
bpy.data.objects['back wall'].hide_render=True
bpy.data.objects['doorway'].hide_render=True
bpy.data.objects['open door'].hide_render=True
bpy.data.objects['door handle'].hide_render=True
wall=bpy.data.materials['walls']; door_mat=bpy.data.materials['warm white']; metal=bpy.data.materials['brushed silver']
def box(name,loc,dim,mat):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=name; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(mat); return o
box('opening left wall',(-1.3875,4.05,1.65),(1.725,.12,3.3),wall)
box('opening right wall',(1.3875,4.05,1.65),(1.725,.12,3.3),wall)
box('opening lintel',(0,4.05,2.92),(1.05,.12,.76),wall)
# vertical hinge at right jamb, leaf and handle parented to pivot
bpy.ops.object.empty_add(location=(.525,3.98,0)); pivot=bpy.context.object; pivot.name='door hinge'; pivot.rotation_euler.z=math.radians(35)
leaf=box('hinged door',(0,0,0),(.88,.055,2.52),door_mat); leaf.parent=pivot; leaf.location=(-.44,0,1.26)
handle=box('hinged handle',(0,0,0),(.08,.05,.025),metal); handle.parent=pivot; handle.location=(-.78,-.05,1.25)
s.render.filepath='/app/door_candidate.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/door_candidate.blend')
bpy.ops.render.render(write_still=True)
print('CANDIDATE written')
