import bpy, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
base = Matrix.Translation(Vector((3,-2,0))) @ Matrix.Rotation(math.radians(37),4,'Z')
def box(name,pos,size):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj=bpy.context.object; obj.name=name
    obj.matrix_world=base @ Matrix.Translation(Vector(pos)) @ Matrix.Diagonal((*size,1))
    return obj
left=box('left',(-1.5,0,1),(1,0.4,2))
right=box('right',(1.5,0,1),(1,0.4,2))
lintel=box('lintel',(0,0,2.25),(4,0.4,0.5))
trim=box('trim',(0.25,0,1),(0.2,0.5,0.5))
bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
def sample(objects,x,z):
    origin=base @ Vector((x,-1,z)); direction=base.to_3x3() @ Vector((0,1,0)); hits=[]
    for obj in objects:
        ev=obj.evaluated_get(dg); mesh=ev.to_mesh()
        try:
            verts=[ev.matrix_world @ v.co for v in mesh.vertices]
            faces=[tuple(p.vertices) for p in mesh.polygons]
            if BVHTree.FromPolygons(verts,faces).ray_cast(origin,direction,2)[0] is not None: hits.append(obj.name)
        finally: ev.to_mesh_clear()
    return hits
walls=[left,right,lintel]
r=[sample(walls,0,1),sample(walls,1.5,1),sample(walls,0,2.25),sample(walls+[trim],0.25,1),sample(walls,0.25,1),sample([left,lintel],1.5,1)]
print('OBSERVED',r)
assert r == [[],['right'],['lintel'],['trim'],[],[]]
print('APERTURE_INDEPENDENT_PASS')
