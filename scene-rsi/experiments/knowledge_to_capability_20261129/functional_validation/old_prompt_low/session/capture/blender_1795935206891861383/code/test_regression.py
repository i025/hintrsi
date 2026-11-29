import sys, math, bpy
sys.path.insert(0,'/app/library')
import spatial, appearance, support
# Distinct parent behavior probes, invoking the unchanged candidate entry points.
try: spatial.hinge_positions((0,0,0),-1,[0])
except ValueError: print('REG_HINGE negative width rejected',flush=True)
else: raise AssertionError('negative width accepted')
try: appearance.directional_stone('invalid',scale=(1,2))
except ValueError: print('REG_MATERIAL invalid scale rejected',flush=True)
else: raise AssertionError('invalid scale accepted')
bpy.ops.mesh.primitive_cube_add(size=2,location=(0,0,3)); obj=bpy.context.object
bpy.context.view_layer.update()
r=support.sample_support(obj,[])
print('REG_SUPPORT',r,flush=True)
assert r['category']=='unknown support' and r['gaps']==[]
print('REG_ALL_PASS',flush=True)
