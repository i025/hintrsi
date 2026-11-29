import bpy
from mathutils import Vector
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def box(name, loc, dims):
 bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=name; o.dimensions=dims; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); return o
wall=box('solid wall',(0,0,1),(4,.2,2))
patch=box('dark patch',(0,-.11,1),(1,.01,1.5))
target=box('behind wall',(0,.5,1),(.3,.1,.3))
bpy.context.view_layer.update()
def cast(label):
 origin=Vector((0,-3,1)); direction=Vector((0,1,0)); dg=bpy.context.evaluated_depsgraph_get(); hit, loc, normal, face, obj, matrix=bpy.context.scene.ray_cast(dg,origin,direction,distance=6); print(label, obj.name if hit else 'miss')
cast('patch visible')
patch.hide_set(True); bpy.context.view_layer.update(); cast('patch hidden')
wall.hide_set(True); bpy.context.view_layer.update(); cast('wall and patch hidden')
