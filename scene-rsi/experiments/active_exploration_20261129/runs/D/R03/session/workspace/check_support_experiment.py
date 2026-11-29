import bpy, sys
sys.path.insert(0, '/app/library')
import support
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def box(name, loc, scale):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=scale
    bpy.context.view_layer.update(); return o
floor=box('floor',(0,0,-.1),(4,4,.2))
wheel=box('wheel',(0,0,.1),(.2,.2,.2))
bpy.context.view_layer.update()
for label,z in [('touch',.1),('gap',.12),('penetrate',.08),('outside',.1)]:
    wheel.location.z=z; wheel.location.x=3 if label=='outside' else 0
    bpy.context.view_layer.update()
    print('CASE',label, support.sample_support(wheel,[floor],tolerance=.001,band=.001,ray_margin=1))
# Whole assembly support is not connectivity: wheel touches, fork floats above it.
wheel.location=(0,0,.1); fork=box('fork',(0,0,.6),(.05,.05,.1)); bpy.context.view_layer.update()
print('DISCONNECTED', support.sample_support(wheel,[floor],ray_margin=1), 'wheel_bounds',support.world_bounds(wheel),'fork_bounds',support.world_bounds(fork))
