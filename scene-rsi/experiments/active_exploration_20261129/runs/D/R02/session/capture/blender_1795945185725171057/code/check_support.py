import bpy, sys
sys.path.insert(0, '/app/library')
import support
scene=bpy.context.scene
wheels=[o for o in scene.objects if o.name.startswith('caster wheel')]
print('WHEELS',len(wheels))
for o in wheels:
 print('WHEEL',o.name,'origin',tuple(round(x,5) for x in o.matrix_world.translation),'bounds',support.world_bounds(o))
print('FLOOR_CANDIDATES',[(o.name, support.world_bounds(o)) for o in scene.objects if o.type=='MESH' and ('floor' in o.name.lower())][:15])
floors=[o for o in scene.objects if o.type=='MESH' and 'floor' in o.name.lower()]
for o in wheels:
 print('SUPPORT',o.name,support.sample_support(o,floors,band=0.002))
