import bpy, sys, importlib
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
def box(name, center, scale):
    bpy.ops.mesh.primitive_cube_add(size=2, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    return obj
floor = box('floor', (0,0,-0.1), (2,2,0.1))
body = box('penetrating_body', (0,0,0.45), (0.5,0.5,0.5))
far_floor = box('far_floor', (10,0,-0.1), (1,1,0.1))
bpy.context.view_layer.update()
def run(path):
    sys.path.insert(0, path)
    sys.modules.pop('support', None)
    support = importlib.import_module('support')
    penetration = support.sample_support(body, [floor], tolerance=0.001)
    missed = support.sample_support(body, [far_floor], tolerance=0.001)
    sys.path.pop(0)
    print('module', support.__file__, 'penetration', penetration, 'missed', missed)
    return penetration, missed
candidate = run('/app/library')
parent = run('/evidence/002/library')
for result in (candidate, parent):
    penetration, missed = result
    assert penetration['category'] == 'possible penetration' and len(penetration['gaps']) == 4 and all(abs(g+0.05)<1e-5 for g in penetration['gaps'])
    assert missed['category'] == 'unknown support' and missed['misses'] == 4 and missed['gaps'] == []
assert candidate == parent
print('RESULT_REGRESSION_SUPPORT_PASS')
