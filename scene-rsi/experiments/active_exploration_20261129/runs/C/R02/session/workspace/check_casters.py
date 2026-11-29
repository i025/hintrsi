import bpy, sys
sys.path.insert(0, '/app/library')
import support
s=bpy.context.scene
dg=bpy.context.evaluated_depsgraph_get()
wheels=[o for o in s.objects if o.name.startswith('caster wheel')]
floors=[o for o in s.objects if o.name.startswith('individual oak floor plank')]
print('COUNTS',len(wheels),len(floors))
for o in wheels:
 p=o.matrix_world.translation
 hit=s.ray_cast(dg,(p.x,p.y,.024),(0,0,-1))
 bounds=support.world_bounds(o)
 res=support.sample_support(o,floors,tolerance=.001,band=.001,ray_margin=1)
 print('WHEEL',o.name,'center',tuple(round(x,5) for x in p),'minz',round(bounds[0][2],5),'historical_hit',hit[4].name if hit[0] else None,round(hit[1].z,5) if hit[0] else None,'support',res)
