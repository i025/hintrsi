import bpy,json,sys
s=bpy.context.scene
print('SCENE_ENGINE',s.render.engine,'CAMERA',s.camera.name if s.camera else None,'OBJECTS')
for o in bpy.data.objects:
 print(json.dumps({'name':o.name,'type':o.type,'parent':o.parent.name if o.parent else None,'location':list(o.location),'dimensions':list(o.dimensions),'visible':not o.hide_render,'materials':[x.material.name if x.material else None for x in o.material_slots]}))
