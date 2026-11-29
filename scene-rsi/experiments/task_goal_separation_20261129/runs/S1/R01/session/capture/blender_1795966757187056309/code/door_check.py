import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/scene.blend')
scene=bpy.context.scene
wall_names=['back wall left','back wall right','back wall lintel','back skirting left','back skirting right']
dg=bpy.context.evaluated_depsgraph_get()
def hit(x,z):
    origin=Vector((x,3.7,z)); direction=Vector((0,1,0))
    result=[]
    for name in wall_names:
        obj=bpy.data.objects[name].evaluated_get(dg)
        inv=obj.matrix_world.inverted()
        ok,loc,norm,idx=obj.ray_cast(inv @ origin, (inv.to_3x3() @ direction).normalized(), distance=1.0)
        if ok: result.append(name)
    return result
for p in [(0,1),(-1,1),(1,1),(0,2.8),(0,0.09)]: print('WALL_RAY',p,hit(*p))
for name in ['door hinge','open door','door handle','distant unlit recess']:
    obj=bpy.data.objects[name]; print('OBJECT',name,'parent',obj.parent.name if obj.parent else None,'location',tuple(round(v,4) for v in obj.location))
assert not hit(0,1) and not hit(0,.09)
assert hit(-1,1) and hit(1,1) and hit(0,2.8)
assert bpy.data.objects['open door'].parent == bpy.data.objects['door hinge']
assert bpy.data.objects['door handle'].parent == bpy.data.objects['door hinge']
print('CHECK PASSED: wall aperture samples and parenting')
