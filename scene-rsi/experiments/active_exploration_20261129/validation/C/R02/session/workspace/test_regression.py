import bpy, sys, importlib.util
sys.path.insert(0, '/app/library')
import support
spec=importlib.util.spec_from_file_location('parent_support','/evidence/002/library/support.py')
parent=importlib.util.module_from_spec(spec); spec.loader.exec_module(parent)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def box(name, loc, scale):
    bpy.ops.mesh.primitive_cube_add(size=2, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; return o
obj=box('test_object',(0,0,1),(1,1,1))
partial=box('partial_support',(0,0,-0.1),(0.5,0.5,0.1))
full=box('penetrating_support',(0,0,-0.05),(2,2,0.15))
bpy.context.view_layer.update()
for label, surface, expected in [('misses',partial,'unknown support'),('penetration',full,'possible penetration')]:
    p=parent.sample_support(obj,[surface]); c=support.sample_support(obj,[surface])
    print(label, 'parent:',p,'candidate:',c)
    assert p==c and c['category']==expected
    if label=='misses': assert c['misses']==4 and not c['gaps']
    else: assert c['misses']==0 and all(abs(g+0.1)<1e-5 for g in c['gaps'])
print('SUPPORT_REGRESSION_PASS')
