import bpy
from mathutils import Vector
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def box(name, center, dims):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj=bpy.context.object; obj.name=name; obj.dimensions=dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj
solid=box('solid wall', (0,0,1.5), (4,.2,3))
patch=box('dark patch', (0,-.11,1), (1,.02,2))
left=box('left', (-1.25,3,1.5), (1.5,.2,3))
right=box('right', (1.25,3,1.5), (1.5,.2,3))
lintel=box('lintel', (0,3,2.5), (1,.2,1))
bpy.context.view_layer.update()
def hits(objs, x, y, z):
    out=[]
    for ob in objs:
        inv=ob.matrix_world.inverted(); origin=inv @ Vector((x,y,z)); direction=(inv.to_3x3() @ Vector((0,1,0))).normalized()
        if ob.ray_cast(origin,direction,distance=1)[0]: out.append(ob.name)
    return out
fake=hits([solid],0,-.5,1)
real=hits([left,right,lintel],0,2.5,1)
side=hits([left,right,lintel],1,2.5,1)
top=hits([left,right,lintel],0,2.5,2.5)
print('FAKE_WALL_CENTER',fake,'OPEN_WALL_CENTER',real,'OPEN_SIDE',side,'OPEN_TOP',top)
assert fake == ['solid wall'] and not real and side and top
print('EXPERIMENT PASSED')
