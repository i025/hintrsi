"""Blender-side factual state export and optional common-camera assessment render."""
import bpy
import json
from pathlib import Path
import sys

c=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text());out=Path(c['output']);out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
def rounded(values):return [round(float(x),7) for x in values]
def matrix(m):return [rounded(row) for row in m]
objects=[]
for obj in scene.objects:
    row={'name':obj.name,'type':obj.type,'parent':obj.parent.name if obj.parent else None,'location':rounded(obj.location),
         'rotation_euler':rounded(obj.rotation_euler),'scale':rounded(obj.scale),'dimensions':rounded(obj.dimensions),
         'matrix_world':matrix(obj.matrix_world),'hide_render':obj.hide_render,'modifiers':[{'name':m.name,'type':m.type} for m in obj.modifiers],
         'materials':[slot.material.name if slot.material else None for slot in obj.material_slots]}
    if obj.type=='MESH':row['mesh']={'vertices':len(obj.data.vertices),'polygons':len(obj.data.polygons)}
    if obj.type=='LIGHT':row['light']={'type':obj.data.type,'energy':obj.data.energy,'color':rounded(obj.data.color)}
    objects.append(row)
materials=[]
for mat in bpy.data.materials:
    nodes=[]
    if mat.node_tree:
        for node in mat.node_tree.nodes:
            vals={}
            for socket in node.inputs:
                if socket.is_linked or not hasattr(socket,'default_value'):continue
                val=socket.default_value
                if isinstance(val,(int,float,str,bool)):vals[socket.name]=val
                else:
                    try:vals[socket.name]=rounded(val)
                    except TypeError:pass
            nodes.append({'name':node.name,'type':node.type,'image':node.image.filepath if node.type=='TEX_IMAGE' and node.image else None,'inputs':vals})
    materials.append({'name':mat.name,'diffuse_color':rounded(mat.diffuse_color),'nodes':nodes,
                      'links':[{'from':l.from_node.name+'.'+l.from_socket.name,'to':l.to_node.name+'.'+l.to_socket.name} for l in mat.node_tree.links] if mat.node_tree else []})
cam=scene.camera
camera={'name':cam.name,'matrix_world':matrix(cam.matrix_world),'lens':cam.data.lens,'type':cam.data.type,'ortho_scale':cam.data.ortho_scale,
        'sensor_width':cam.data.sensor_width,'sensor_height':cam.data.sensor_height,'sensor_fit':cam.data.sensor_fit,'shift_x':cam.data.shift_x,'shift_y':cam.data.shift_y} if cam else None
world={'name':scene.world.name,'color':rounded(scene.world.color),'use_nodes':scene.world.use_nodes,'nodes':[]} if scene.world else None
if scene.world and scene.world.node_tree:
    for node in scene.world.node_tree.nodes:
        values={}
        for socket in node.inputs:
            if socket.is_linked or not hasattr(socket,'default_value'):continue
            val=socket.default_value
            if isinstance(val,(int,float,str,bool)):values[socket.name]=val
            else:
                try:values[socket.name]=rounded(val)
                except TypeError:pass
        world['nodes'].append({'name':node.name,'type':node.type,'inputs':values})
    world['links']=[{'from':l.from_node.name+'.'+l.from_socket.name,'to':l.to_node.name+'.'+l.to_socket.name} for l in scene.world.node_tree.links]
state={'blend':bpy.data.filepath,'objects':objects,'materials':materials,'camera':camera,'world':world,
       'color_management':{'view_transform':scene.view_settings.view_transform,'look':scene.view_settings.look,'exposure':scene.view_settings.exposure,'gamma':scene.view_settings.gamma},
       'images':[{'name':im.name,'filepath':im.filepath,'packed':bool(im.packed_file),'source':im.source} for im in bpy.data.images],
       'render':{'engine':scene.render.engine,'resolution_x':scene.render.resolution_x,'resolution_y':scene.render.resolution_y,'percentage':scene.render.resolution_percentage,
                 'pixel_aspect_x':scene.render.pixel_aspect_x,'pixel_aspect_y':scene.render.pixel_aspect_y},
       'comparison_scope':'Technical scene facts, not a perceptual quality or human preference judgment.'}
(out/'state.json').write_text(json.dumps(state,ensure_ascii=False,indent=2))
if c.get('unified_camera') and cam:
    from mathutils import Matrix
    source_state=json.loads(Path(c['unified_camera']).read_text());ref=source_state['camera'];cam.matrix_world=Matrix(ref['matrix_world'])
    for k in ['lens','type','ortho_scale','sensor_width','sensor_height','sensor_fit','shift_x','shift_y']:setattr(cam.data,k,ref[k])
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=32
    scene.render.threads_mode='FIXED';scene.render.threads=4
    source_render=source_state['render']
    scene.render.resolution_x=source_render['resolution_x'];scene.render.resolution_y=source_render['resolution_y'];scene.render.resolution_percentage=source_render['percentage']
    scene.render.pixel_aspect_x=source_render['pixel_aspect_x'];scene.render.pixel_aspect_y=source_render['pixel_aspect_y']
    scene.render.image_settings.file_format='PNG';scene.render.filepath=str(out/'unified.png')
    bpy.ops.render.render(write_still=True)
    (out/'unified_render_protocol.json').write_text(json.dumps({'camera_source':c['unified_camera'],'resolution':[scene.render.resolution_x,scene.render.resolution_y],
        'resolution_percentage':scene.render.resolution_percentage,'pixel_aspect':[scene.render.pixel_aspect_x,scene.render.pixel_aspect_y],'cycles_samples':32,'scene_saved_or_modified':False,
        'limitation':'Common initial world coordinates assumed. If Student changed scale/coordinates, view comparability needs review. This render is assessment-only, not a Student deliverable.'},indent=2))
