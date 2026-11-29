import bpy, sys
sys.path.insert(0, '/app/library')
import support
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def box(name, loc, size):
 bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=name; o.dimensions=size; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return o
floor=box('floor',(0,0,-0.1),(2,2,.2))
for name,z in [('touch',.1),('gap',.2),('penetrate',.05)]:
 obj=box(name,(0,0,z),(.2,.2,.2)); bpy.context.view_layer.update(); print('EXPERIMENT',name,support.sample_support(obj,[floor],tolerance=.001,band=.001,ray_margin=1)); bpy.data.objects.remove(obj,do_unlink=True)
obj=box('off_edge',(2,0,.1),(.2,.2,.2)); bpy.context.view_layer.update(); print('EXPERIMENT off_edge',support.sample_support(obj,[floor],ray_margin=1))
