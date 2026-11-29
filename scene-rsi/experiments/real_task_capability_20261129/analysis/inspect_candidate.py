"""Read-only posthoc inspection; not a student or research-agent action."""
import bpy
import json
from mathutils import Vector

scene=bpy.context.scene
names=['back wall','doorway','open door','door handle','opening left wall','opening right wall','opening lintel','door hinge','hinged door','hinged handle']
objects=[]
for name in names:
    obj=bpy.data.objects.get(name)
    if obj:
        objects.append({'name':name,'type':obj.type,'hide_render':obj.hide_render,
                        'hide_viewport':obj.hide_viewport,'parent':obj.parent.name if obj.parent else None})
rays=[]
for point in ((-.45,3.98,1.5),(-.45,4.0,1.5)):
    origin=Vector(point)
    hit,loc,normal,index,obj,matrix=scene.ray_cast(bpy.context.evaluated_depsgraph_get(),origin,Vector((0,1,0)),distance=2)
    rays.append({'origin':list(origin),'hit':hit,'object':obj.name if obj else None,'location':list(loc) if hit else None})
print('POSTHOC_STATE', json.dumps({'objects':objects,'rays':rays,
    'note':'Render visibility and ray behavior are different; these are two rays, not a full collision or swing test.'}))
