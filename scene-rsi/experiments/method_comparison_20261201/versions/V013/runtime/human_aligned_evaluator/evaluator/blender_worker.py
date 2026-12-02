"""Fixed read-only Blender operations; never saves or edits the input .blend."""
import json
import math
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Vector

def vec(v):return [float(x) for x in v]
def matrix(m):return [vec(r) for r in m]
def bounds(points):
    if not points:return None
    low=[min(p[i] for p in points) for i in range(3)];high=[max(p[i] for p in points) for i in range(3)]
    return {'minimum':low,'maximum':high,'extent':[high[i]-low[i] for i in range(3)]}

def main(request):
    scene=bpy.context.scene;deps=bpy.context.evaluated_depsgraph_get();args=request.get('arguments',{})
    objects=sorted(scene.objects,key=lambda o:o.name_full);byid={f'O{i+1:04d}':o for i,o in enumerate(objects)}
    ids={o.name_full:k for k,o in byid.items()};materials=sorted(bpy.data.materials,key=lambda m:m.name_full)
    mids={m.name_full:f'M{i+1:04d}' for i,m in enumerate(materials)}
    instances=[]
    for inst in deps.object_instances:
        if inst.is_instance:instances.append((inst.object.original.name_full,tuple(inst.persistent_id),
            {'object':inst.object,'parent':inst.parent,'persistent_id':tuple(inst.persistent_id),'matrix_world':inst.matrix_world.copy()}))
    instances.sort(key=lambda x:(x[0],x[1]));instance_ids={f'I{i+1:04d}':inst for i,(_,_,inst) in enumerate(instances)}
    def resolve(ident):
        if ident in byid:
            o=byid[ident];return o.evaluated_get(deps),o.matrix_world,o
        if ident in instance_ids:
            ins=instance_ids[ident];return ins['object'],ins['matrix_world'],ins['object'].original
        raise LookupError('Unknown object ID: '+str(ident))
    def points(ident):
        o,m,original=resolve(ident)
        return [m@Vector(v) for v in o.bound_box] if o.type in ['MESH','CURVE','SURFACE','FONT','META','VOLUME'] else [m.translation]
    def transform_record(ident):
        o,m,original=resolve(ident);local=[Vector(v) for v in o.bound_box]
        b=bounds(local);geometry={'method':'evaluated_get(depsgraph).to_mesh()','evaluated':True}
        if o.type in ['MESH','CURVE','SURFACE','FONT','META']:
            mesh=o.to_mesh()
            if mesh:
                geometry.update(vertices=len(mesh.vertices),edges=len(mesh.edges),polygons=len(mesh.polygons));o.to_mesh_clear()
            else:geometry['available']=False
        else:geometry={'method':'non-mesh object','supported':False}
        return {'id':ident,'name':original.name_full,'type':o.type,'is_instance':ident in instance_ids,
            'world_matrix':matrix(m),'object_local_matrix':matrix(original.matrix_local),'world_origin':vec(m.translation),
            'evaluated_local_axis_bbox':b,'world_axis_bbox':bounds(points(ident)),
            'transformed_local_axis_lengths':[float(m.to_3x3().col[i].length*(b['extent'][i] if b else 0)) for i in range(3)],
            'geometry':geometry,'modifiers':[{'name':mod.name,'type':mod.type,'show_render':mod.show_render,'show_viewport':mod.show_viewport} for mod in original.modifiers],
            'limitations':['Axis dimensions are not semantic width/depth/height. Evaluated geometry follows this depsgraph/view layer; render-only modifier settings may differ.']}
    op=request['operation'];result={'status':'ok','frame':scene.frame_current,'view_layer':bpy.context.view_layer.name,
        'blender_version':bpy.app.version_string,'units':{'system':scene.unit_settings.system,'scale_length':scene.unit_settings.scale_length},
        'object_id_scope':'Stable sorted names in this immutable snapshot/frame/view layer; instance IDs use persistent_id. Not semantic furniture IDs.',
        'limitations':[]}
    if op=='inspect_scene':
        items=[]
        for ident,o in byid.items():
            if args.get('name_contains','').lower() not in o.name.lower():continue
            items.append({'id':ident,'name':o.name,'type':o.type,'parent_id':ids.get(o.parent.name_full) if o.parent else None,
                'collections':[c.name for c in o.users_collection],'hide_render':o.hide_render,'hide_viewport':o.hide_viewport,
                'visible_in_view_layer':o.visible_get(),'instance_type':o.instance_type,'instance_collection':o.instance_collection.name if o.instance_collection else None,
                'world_origin':vec(o.matrix_world.translation),'material_ids':[mids[s.material.name_full] for s in o.material_slots if s.material]})
        limit=min(max(int(args.get('limit',60)),1),120)
        from collections import Counter
        result.update(total_objects=len(objects),type_counts=dict(Counter(o.type for o in objects)),matched_objects=len(items),objects=items[:limit],omitted=len(items)-min(len(items),limit),
            instances=[{'id':k,'source_name':v['object'].original.name_full,'source_object_id':ids.get(v['object'].original.name_full),'parent_id':ids.get(v['parent'].original.name_full) if v['parent'] else None,'persistent_id':list(v['persistent_id']),'world_matrix':matrix(v['matrix_world'])} for k,v in list(instance_ids.items())[:limit]],
            total_instances=len(instances),materials=[{'id':mids[m.name_full],'name':m.name} for m in materials],
            camera={'object_id':ids.get(scene.camera.name_full),'world_matrix':matrix(scene.camera.matrix_world),'lens':scene.camera.data.lens,'type':scene.camera.data.type} if scene.camera else None,
            lights=[{'id':ids[o.name_full],'type':o.data.type,'energy':o.data.energy,'color':vec(o.data.color)} for o in objects if o.type=='LIGHT'],
            render={'engine':scene.render.engine,'resolution':[scene.render.resolution_x,scene.render.resolution_y],'percentage':scene.render.resolution_percentage,
                    'pixel_aspect':[scene.render.pixel_aspect_x,scene.render.pixel_aspect_y],'view_transform':scene.view_settings.view_transform,'look':scene.view_settings.look,'exposure':scene.view_settings.exposure,'gamma':scene.view_settings.gamma})
        result['limitations']+=['Objects/instances/parts are not semantic object counts. Groups remain provisional. Hidden and render-visible flags are distinct.']
    elif op=='inspect_object':
        target=args.get('object_ids') or [args['object_id']]
        result.update(objects=[transform_record(k) for k in target],group_world_bbox=bounds([p for k in target for p in points(k)]),semantic_group='Caller-proposed, not automatically verified')
    elif op=='inspect_material':
        target=args.get('object_id');chosen=[]
        if target:
            _,_,original=resolve(target);chosen=[s.material for s in original.material_slots if s.material]
        elif args.get('material_id'):
            chosen=[m for m in materials if mids[m.name_full]==args['material_id']]
            if not chosen:raise LookupError('Unknown material ID')
        else:chosen=materials[:12]
        records=[];missing=[]
        for material in dict.fromkeys(chosen):
            tree=material.node_tree;nodes=[];links=[]
            if tree:
                for n in tree.nodes:
                    node={'name':n.name,'type':n.bl_idname}
                    if n.type=='BSDF_PRINCIPLED':
                        parameters={}
                        for socket in n.inputs:
                            if socket.name in ['Base Color','Metallic','Roughness','IOR','Alpha','Transmission Weight','Coat Weight','Emission Color','Emission Strength','Normal']:
                                value=getattr(socket,'default_value',None)
                                parameters[socket.name]={'linked':socket.is_linked,'value':vec(value) if hasattr(value,'__len__') else value}
                        node['parameters']=parameters
                    if n.type=='TEX_IMAGE' and n.image:
                        image=n.image;raw=bpy.path.abspath(image.filepath);packed=bool(image.packed_file or len(image.packed_files))
                        usable=packed or bool(raw and Path(raw).is_file());node['image']={'name':image.name,'filename':Path(image.filepath).name,'packed':packed,'source':image.source,'available':usable,'size':list(image.size)}
                        if not usable and image.source=='FILE':missing.append({'image':image.name,'filename':Path(image.filepath).name})
                    if n.type=='GROUP' and n.node_tree:node['group_name']=n.node_tree.name;node['group_node_types']=[x.bl_idname for x in n.node_tree.nodes]
                    nodes.append(node)
                links=[{'from':[l.from_node.name,l.from_socket.name],'to':[l.to_node.name,l.to_socket.name]} for l in tree.links]
            records.append({'id':mids[material.name_full],'name':material.name,'use_nodes':material.use_nodes,'diffuse_color':vec(material.diffuse_color),
                'nodes':nodes[:60],'node_count':len(nodes),'links':links[:120],'link_count':len(links)})
        result.update(materials=records,missing_resources=missing)
        if missing:result['status']='partial'
        result['limitations']+=['Appearance requires an actual material render. No image nodes does not imply no texture. Packed and procedural resources are distinct. Nested group types are indexed, not a complete recursive shader interpretation.']
    elif op=='measure_relation':
        a=args['object_a'];b=args['object_b'];_,ma,_=resolve(a);_,mb,_=resolve(b);ba=bounds(points(a));bb=bounds(points(b))
        gaps=[max(ba['minimum'][i]-bb['maximum'][i],bb['minimum'][i]-ba['maximum'][i],0) for i in range(3)]
        result.update(objects=[a,b],coordinate_system='world axes of current Student scene',origin_distance=float((ma.translation-mb.translation).length),
            relative_origin_b_minus_a=vec(mb.translation-ma.translation),a_world_bbox=ba,b_world_bbox=bb,
            bbox_separation_lower_bound=math.sqrt(sum(x*x for x in gaps)),bbox_overlap_candidate=all(x==0 for x in gaps),
            surface_distance={'status':'unsupported','value':None},semantic_relation={'status':'unknown','value':None},
            method='Euclidean origin distance and axis-aligned bounding-volume separation, not exact surface contact')
        result['limitations']+=['Bounding overlap is not mesh intersection. Bounding gap is not exact surface distance. Blender units are not known target dimensions; no semantic against-wall/contact truth inferred.']
    elif op in ['render_view','render_closeup']:
        original={'camera':scene.camera.name if scene.camera else None,'camera_world_matrix':matrix(scene.camera.matrix_world) if scene.camera else None,
            'engine':scene.render.engine,'resolution':[scene.render.resolution_x,scene.render.resolution_y],'percentage':scene.render.resolution_percentage,
            'pixel_aspect':[scene.render.pixel_aspect_x,scene.render.pixel_aspect_y],'view_transform':scene.view_settings.view_transform,'look':scene.view_settings.look,'exposure':scene.view_settings.exposure,'gamma':scene.view_settings.gamma}
        view=args.get('view','overall');changes=[];targets=args.get('object_ids',[])
        if op=='render_closeup' and not targets:raise ValueError('Closeup requires explicit object_ids')
        for k in targets:resolve(k)
        if args.get('isolate',False):
            if not targets:raise ValueError('Isolation requires explicit objects')
            keep={resolve(k)[2].name_full for k in targets};hidden=[]
            for o in objects:
                if o.type not in ['LIGHT','CAMERA'] and o.name_full not in keep:o.hide_render=True;hidden.append(ids[o.name_full])
            changes.append({'kind':'explicit_isolation','hidden_object_ids':hidden,'lighting_and_occlusion_may_change':True})
        if args.get('hide_object_ids'):
            for ident in args['hide_object_ids']:resolve(ident)[2].hide_render=True
            changes.append({'kind':'explicit_hide','objects':args['hide_object_ids']})
        diagnostic=view!='original' or op=='render_closeup' or bool(changes)
        if view=='original' and not scene.camera:raise ValueError('No original Student camera available')
        if view!='original' or op=='render_closeup':
            candidates=targets or [k for k,o in byid.items() if o.type in ['MESH','CURVE','SURFACE','FONT'] and not o.hide_render]
            b=bounds([p for k in candidates for p in points(k)])
            if not b:raise ValueError('No bounded geometry for diagnostic framing')
            center=Vector([(a+b)/2 for a,b in zip(b['minimum'],b['maximum'])]);radius=max(Vector(b['extent']).length/2,.05)
            if op=='render_closeup' and scene.camera:direction=(scene.camera.matrix_world.translation-center).normalized()
            else:direction=Vector({'top':(0,0,1),'side':(1,0,.12),'front':(0,-1,.12),'overall':(1,-1,.8)}.get(view,(1,-1,.8))).normalized()
            data=bpy.data.cameras.new('__evaluation_camera');cam=bpy.data.objects.new('__evaluation_camera',data);scene.collection.objects.link(cam)
            data.type='ORTHO';aspect=(scene.render.resolution_x*scene.render.pixel_aspect_x)/(scene.render.resolution_y*scene.render.pixel_aspect_y)
            data.ortho_scale=radius*2.4*max(1,aspect);data.clip_end=max(radius*20,100)
            cam.location=center+direction*radius*4;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();scene.camera=cam
            bpy.context.view_layer.update()
            changes.append({'kind':'temporary_diagnostic_camera','view':view,'target_ids':targets,'world_matrix':matrix(cam.matrix_world),'projection':'ORTHO','ortho_scale':data.ortho_scale})
        maximum=int(request.get('render_max_dimension',640));effective=max(scene.render.resolution_x,scene.render.resolution_y)*scene.render.resolution_percentage/100
        if effective>maximum:
            scene.render.resolution_percentage=max(1,int(scene.render.resolution_percentage*maximum/effective));changes.append({'kind':'explicit_resolution_limit','percentage':scene.render.resolution_percentage,'maximum_dimension':maximum})
        scene.render.threads_mode='FIXED';scene.render.threads=4
        if scene.render.engine=='CYCLES':scene.cycles.device='CPU'
        scene.render.image_settings.file_format='PNG';scene.render.filepath=request['image_path']
        bpy.ops.render.render(write_still=True)
        result.update(image_path=request['image_path'],diagnostic=diagnostic,original_settings=original,inspection_changes=changes,
            rendered_settings={'camera':scene.camera.name,'world_matrix':matrix(scene.camera.matrix_world),'engine':scene.render.engine,
                'resolution':[scene.render.resolution_x,scene.render.resolution_y],'percentage':scene.render.resolution_percentage,
                'pixel_aspect':[scene.render.pixel_aspect_x,scene.render.pixel_aspect_y],'device':'CPU','threads':4},
            input_scene_saved=False)
        result['limitations']+=['Lights, materials and color management preserved. Additional viewpoint visibility is not target-GT truth. Occluders remain unless explicitly listed; a hidden object in a diagnostic view is not proof of absence.']
    else:raise ValueError('Unsupported fixed operation '+op)
    return result

if __name__=='__main__':
    config=Path(sys.argv[sys.argv.index('--')+1]);request=json.loads(config.read_text())
    try:result=main(request)
    except LookupError as error:result={'status':'unknown','error':str(error),'limitations':['Object/material identity unavailable; not a clean bill of health.']}
    except Exception as error:result={'status':'failed','error':type(error).__name__+': '+str(error),'traceback':traceback.format_exc(),'limitations':['Tool failed; no absence-of-defect conclusion.']}
    Path(request['result_path']).write_text(json.dumps(result,ensure_ascii=False,indent=2))
