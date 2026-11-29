import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
def box(name, center, scale):
    bpy.ops.mesh.primitive_cube_add(size=2, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    return obj
floor = box('selected_floor', (0, 0, -0.1), (4, 4, 0.1))
wheel = box('floating_wheel', (0, 0, 0.55), (0.5, 0.5, 0.5))
block = box('intervening_block', (2, 0, 0.25), (0.3, 0.3, 0.25))
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
scene = bpy.context.scene
# Cast from inside the wheel so the downward scene ray hits its lower surface.
hit, point, normal, face, obj, matrix = scene.ray_cast(dg, Vector((0,0,0.55)), Vector((0,0,-1)))
print('self-ray:', hit, obj.name if obj else None, tuple(point))
tree = BVHTree.FromObject(floor, dg)
# BVH FromObject uses object-local coordinates; transform rays/hits explicitly.
def floor_z(x, y, z):
    inv = floor.matrix_world.inverted()
    origin = inv @ Vector((x,y,z))
    direction = (inv.to_3x3() @ Vector((0,0,-1))).normalized()
    p, n, index, distance = tree.ray_cast(origin, direction)
    return (floor.matrix_world @ p).z if p is not None else None
fz = floor_z(0,0,0.55)
print('floor_z:', fz, 'wheel_bottom:', 0.05, 'gap:', 0.05-fz)
assert hit and obj.name == 'floating_wheel' and abs(point.z-0.05)<1e-5 and abs(fz)<1e-5 and abs((0.05-fz)-0.05)<1e-5
print('RESULT_WARNING_SELF_PASS')
hit2, p2, n2, f2, o2, m2 = scene.ray_cast(dg, Vector((2,0,2)), Vector((0,0,-1)))
fz2 = floor_z(2,0,2)
print('obstruction-ray:', hit2, o2.name if o2 else None, tuple(p2), 'floor_z:', fz2)
assert hit2 and o2.name == 'intervening_block' and abs(p2.z-0.5)<1e-5 and abs(fz2)<1e-5
print('RESULT_WARNING_OBSTRUCTION_PASS')
