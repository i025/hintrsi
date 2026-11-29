import bpy, sys
from mathutils import Vector
sys.path.insert(0, '/app/library')
import support
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def box(name, location, scale):
    bpy.ops.mesh.primitive_cube_add(size=2, location=location)
    o=bpy.context.object; o.name=name; o.scale=scale
    return o
floor=box('intended_floor', (0,0,-0.3), (3,3,0.1))
wheel=box('wheel', (0,0,1), (0.5,0.5,1))
fork=box('detached_fork', (0,0,3), (0.2,0.2,0.2))
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
hit, pos, normal, index, obj, matrix = bpy.context.scene.ray_cast(dg, Vector((0,0,0.1)), Vector((0,0,-1)))
result=support.sample_support(wheel,[floor])
bounds=support.world_bounds(wheel); fork_bounds=support.world_bounds(fork)
print('whole_scene:', hit, obj.name if obj else None, tuple(pos))
print('explicit:', result, 'wheel_bounds:', bounds, 'fork_bounds:', fork_bounds)
assert hit and obj == wheel and abs(pos.z-bounds[0][2])<1e-5
assert result['category']=='positive gap' and result['misses']==0 and all(abs(g-0.2)<1e-5 for g in result['gaps'])
assert fork_bounds[0][2] > bounds[1][2]
print('IDENTITY_WORKFLOW_PASS')
