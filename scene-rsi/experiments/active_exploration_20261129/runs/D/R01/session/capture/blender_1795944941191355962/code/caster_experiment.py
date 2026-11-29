import bpy, sys, json
from mathutils import Vector
sys.path.insert(0, '/app/library')
import support

def clear():
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
def box(name, loc, scale):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=name; o.dimensions=scale; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); return o

def synthetic(gap, obstruction):
    clear(); floor=box('floor',(0,0,-.05),(3,3,.1)); wheel=box('wheel',(0,0,.1+gap),(.2,.2,.2))
    if obstruction: box('obstruction',(0,0,.015),(.1,.1,.01))
    bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
    hit=bpy.context.scene.ray_cast(dg,Vector((0,0,.024)),Vector((0,0,-1)))
    return {'gap':gap,'obstruction':obstruction,'historical_estimated_bottom':round(wheel.matrix_world.translation.z-.1,5),'historical_hit_z':round(hit[1].z,5) if hit[0] else None,'historical_hit_object':hit[4].name if hit[0] else None,'helper':support.sample_support(wheel,[floor],tolerance=.001,band=.001,ray_margin=1)}

out={'synthetic':[synthetic(0,False),synthetic(.02,False),synthetic(0,True)]}
path='/evidence/013/workspace/scene.blend'
bpy.ops.wm.open_mainfile(filepath=path,load_ui=False)
wheels=[o for o in bpy.context.scene.objects if o.name.startswith('caster wheel')]
floors=[o for o in bpy.context.scene.objects if o.name.startswith('individual oak floor plank')]
bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); rows=[]
for o in wheels:
    p=o.matrix_world.translation; h=bpy.context.scene.ray_cast(dg,Vector((p.x,p.y,.024)),Vector((0,0,-1)))
    rows.append({'wheel':o.name,'calculated_bottom':round(p.z-.075,5),'evaluated_min_z':support.world_bounds(o)[0][2], 'scene_ray_z':h[1].z if h[0] else None,'scene_ray_object':h[4].name if h[0] else None,'explicit_plank_support':support.sample_support(o,floors,tolerance=.001,band=.001,ray_margin=1)})
out['historical_workspace_scene']={'path':path,'warning':'not established as the file loaded by R2-X4','wheel_count':len(wheels),'plank_count':len(floors),'wheels':rows}
with open('/app/caster_observations.json','w') as f: json.dump(out,f,indent=2)
print(json.dumps(out,indent=2))
