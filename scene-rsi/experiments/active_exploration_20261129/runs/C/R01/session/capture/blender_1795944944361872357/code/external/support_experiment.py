import bpy, sys
sys.path.insert(0, '/app/library')
import support
from mathutils import Vector
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def cube(name, loc, size):
 bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=name; o.dimensions=size; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return o
floor=cube('floor',(0,0,-0.1),(3,3,0.2))
wheel=cube('sample',(0,0,0.1),(0.2,0.2,0.2))
bpy.context.view_layer.update()
for z in (0.1,0.15,0.08):
 wheel.location.z=z; bpy.context.view_layer.update(); print('CHECK',z,support.sample_support(wheel,[floor],tolerance=0.001,band=0.001,ray_margin=1))
# Intruding unrelated object masks support if scene-wide rays are used
block=cube('unrelated',(0,0,0.035),(0.1,0.1,0.01)); bpy.context.view_layer.update()
h=bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(),Vector((0,0,0.08)),Vector((0,0,-1)))
print('SCENE_RAY_HIT',h[4].name,tuple(h[1]))
print('FLOOR_ONLY',support.sample_support(wheel,[floor],ray_margin=1))
