"""Read-only Blender inspection tools for one student scene.

The outer CLI copies the input before opening it; Blender never saves the copy.
All results are JSON, including errors. Diagnostic renders are explicitly marked.
"""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument('--blend', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--timeout', type=int, default=180)
    sub = parser.add_subparsers(dest='operation', required=True)
    p = sub.add_parser('inspect_scene')
    p.add_argument('--offset', type=int, default=0)
    p.add_argument('--limit', type=int, default=150)
    for name in ('inspect_object', 'inspect_material'):
        p = sub.add_parser(name)
        p.add_argument('--object-id', required=True)
    p = sub.add_parser('measure_relation')
    p.add_argument('--object-id', required=True)
    p.add_argument('--other-id', required=True)
    p = sub.add_parser('render_view')
    p.add_argument('--view', choices=['camera', 'overview', 'side', 'top'], required=True)
    p.add_argument('--image', required=True)
    p = sub.add_parser('render_closeup')
    p.add_argument('--object-id', required=True)
    p.add_argument('--image', required=True)
    return parser.parse_args()


def main():
    args = cli()
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    result = {'status': 'error', 'operation': args.operation, 'evidence_path': str(output), 'result': None, 'limitations': []}
    budget_path = Path(os.environ.get('HAE_VIEW_BUDGET_FILE', '/app/evidence/view_budget.json'))
    diagnostic = args.operation == 'render_closeup' or (args.operation == 'render_view' and args.view != 'camera')
    render_lock = None
    try:
        if args.operation in ('render_view', 'render_closeup'):
            render_lock = open('/tmp/hae_blender_render.lock', 'w')
            fcntl.flock(render_lock, fcntl.LOCK_EX)
        blend = Path(args.blend).resolve()
        if not blend.is_file():
            raise FileNotFoundError('Student .blend not found: ' + str(blend))
        budget = None
        if diagnostic and budget_path.is_file():
            budget = json.loads(budget_path.read_text())
            if budget['used'] >= budget['limit']:
                raise RuntimeError('Diagnostic view budget exhausted')
        if getattr(args, 'image', None):
            args.image = str(Path(args.image).resolve())
            Path(args.image).parent.mkdir(parents=True, exist_ok=True)
        blender = os.environ.get('HAE_BLENDER') or ('/opt/blender/blender' if Path('/opt/blender/blender').exists() else shutil.which('blender'))
        if not blender:
            raise FileNotFoundError('Blender executable not found; set HAE_BLENDER')
        with tempfile.TemporaryDirectory(prefix='hae-scene-') as temp:
            copied = Path(temp) / 'scene.blend'
            child_result = Path(temp) / 'result.json'
            shutil.copyfile(blend, copied)
            payload = dict(vars(args), original_dir=str(blend.parent), child_result=str(child_result))
            command = [blender, '-b', str(copied), '-t', '4', '--disable-autoexec', '--python', str(Path(__file__).resolve()), '--', json.dumps(payload)]
            env = dict(os.environ, OMP_NUM_THREADS='4', OPENBLAS_NUM_THREADS='1', CUDA_VISIBLE_DEVICES='', LIBGL_ALWAYS_SOFTWARE='1', EGL_PLATFORM='surfaceless')
            completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=args.timeout, env=env)
            if not child_result.is_file():
                raise RuntimeError('Blender failed (exit %s): %s' % (completed.returncode, (completed.stderr + '\n' + completed.stdout)[-2500:]))
            result.update(json.loads(child_result.read_text()))
            result['blender_exit_code'] = completed.returncode
            if completed.returncode != 0:
                result['status'] = 'error'
                result['limitations'].append('Blender exited unsuccessfully.')
            if diagnostic and result['status'] == 'ok' and budget is not None:
                budget['used'] += 1
                budget_path.write_text(json.dumps(budget, indent=2))
    except subprocess.TimeoutExpired:
        result['error'] = 'Blender timed out after %s seconds' % args.timeout
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        result['error'] = str(error)
    finally:
        if render_lock is not None:
            render_lock.close()
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['status'] == 'ok' else 1


def blender_main(payload):
    import bpy
    from mathutils import Vector

    def vector(v):
        return [round(float(x), 6) for x in v]

    # The input is copied; rebase existing relative resources to its original directory
    # in this temporary session so the copy does not break student resource links.
    for image in bpy.data.images:
        if image.source == 'FILE' and image.filepath.startswith('//'):
            image.filepath = os.path.join(payload['original_dir'], image.filepath[2:])
    scene = bpy.context.scene
    layer = bpy.context.view_layer
    depsgraph = bpy.context.evaluated_depsgraph_get()
    objects = sorted(bpy.data.objects, key=lambda obj: obj.name)
    ids = {'obj_%04d' % (index + 1): obj for index, obj in enumerate(objects)}
    reverse = {obj.name: key for key, obj in ids.items()}

    def obj_for(key):
        if key not in ids:
            raise ValueError('Unknown object ID: ' + str(key))
        return ids[key]

    def visibility(obj):
        try:
            visible = obj.visible_get(view_layer=layer)
        except RuntimeError:
            visible = None
        return {'hide_render': bool(obj.hide_render), 'hide_viewport': bool(obj.hide_viewport), 'visible_in_view_layer': visible,
                }

    def bounds(obj):
        if obj.type not in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META'):
            return None
        evaluated = obj.evaluated_get(depsgraph)
        corners = [evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box]
        low = [min(p[i] for p in corners) for i in range(3)]
        high = [max(p[i] for p in corners) for i in range(3)]
        return vector(low), vector(high)

    def overview(obj):
        return {'id': reverse[obj.name], 'name': obj.name, 'type': obj.type,
                'parent_id': reverse.get(obj.parent.name) if obj.parent else None,
                'collections': sorted(c.name for c in obj.users_collection), 'instance_type': obj.instance_type,
                'instance_collection': obj.instance_collection.name if obj.instance_collection else None,
                'visibility': visibility(obj), 'world_location': vector(obj.matrix_world.translation),
                'materials': [slot.material.name if slot.material else None for slot in obj.material_slots]}

    op = payload['operation']
    missing_images = [{'name': image.name, 'path': bpy.path.abspath(image.filepath)} for image in bpy.data.images
                      if image.source == 'FILE' and image.filepath and not image.packed_file
                      and not os.path.isfile(bpy.path.abspath(image.filepath))]
    result = {'status': 'ok', 'result': None, 'limitations': [], 'missing_image_resources': missing_images}
    if missing_images:
        result['limitations'].append('Some image resources are unavailable in this session; appearance may differ.')
    try:
        if op == 'inspect_scene':
            instances = []
            for instance in depsgraph.object_instances:
                if instance.is_instance:
                    instances.append({'object_id': reverse.get(instance.object.original.name),
                                      'parent_id': reverse.get(instance.parent.original.name) if instance.parent else None,
                                      'world_translation': vector(instance.matrix_world.translation)})
            result['result'] = {'frame': scene.frame_current, 'view_layer': layer.name,
                                'units': {'system': scene.unit_settings.system, 'scale_length': scene.unit_settings.scale_length},
                                'objects': [overview(obj) for obj in objects[max(0, payload['offset']):max(0, payload['offset']) + min(max(1, payload['limit']), 250)]],
                                'object_count': len(objects), 'object_offset': max(0, payload['offset']),
                                'next_offset': max(0, payload['offset']) + min(max(1, payload['limit']), 250) if max(0, payload['offset']) + min(max(1, payload['limit']), 250) < len(objects) else None,
                                'evaluated_instances': instances[:100], 'evaluated_instance_count': len(instances),
                                'active_camera_id': reverse.get(scene.camera.name) if scene.camera else None,
                                'linked_libraries': [{'name': lib.name, 'path': lib.filepath} for lib in bpy.data.libraries],
                                'render_engine': scene.render.engine,
                                'resolution': [scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage],
                                'cameras': [{'id': reverse[o.name], 'lens': o.data.lens, 'type': o.data.type} for o in objects if o.type == 'CAMERA'],
                                'lights': [{'id': reverse[o.name], 'type': o.data.type, 'energy': o.data.energy, 'color': vector(o.data.color)} for o in objects if o.type == 'LIGHT']}
            result['limitations'].append('Objects and instances are not semantic furniture groups; names are clues only. Collection exclusion and instances can affect rendered visibility. Scene objects are paginated; at most 100 instances are listed.')
        elif op == 'inspect_object':
            obj = obj_for(payload['object_id'])
            evaluated = obj.evaluated_get(depsgraph)
            box = bounds(obj)
            geometry = {'method': 'evaluated dependency graph', 'modifiers': [m.type for m in obj.modifiers]}
            if obj.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META'):
                mesh = evaluated.to_mesh()
                if mesh:
                    geometry.update(vertices=len(mesh.vertices), edges=len(mesh.edges), polygons=len(mesh.polygons))
                    evaluated.to_mesh_clear()
            result['result'] = dict(overview(obj), frame=scene.frame_current, view_layer=layer.name,
                                    world_matrix=[vector(row) for row in obj.matrix_world], blender_dimensions=vector(obj.dimensions),
                                    evaluated_local_aabb={'min': vector([min(c[i] for c in evaluated.bound_box) for i in range(3)]), 'max': vector([max(c[i] for c in evaluated.bound_box) for i in range(3)])} if box else None,
                                    world_aabb={'min': box[0], 'max': box[1], 'extent': vector([box[1][i]-box[0][i] for i in range(3)])} if box else None,
                                    geometry=geometry)
            result['limitations'].append('World AABB axes are not object semantic width/depth; dimensions include object transform and depend on the current frame.')
        elif op == 'inspect_material':
            obj = obj_for(payload['object_id'])
            materials = []
            for slot in obj.material_slots:
                mat = slot.material
                if mat is None:
                    materials.append(None)
                    continue
                nodes, links = [], []
                if mat.use_nodes and mat.node_tree:
                    for node in mat.node_tree.nodes:
                        entry = {'name': node.name, 'type': node.bl_idname}
                        if node.type == 'TEX_IMAGE':
                            image = node.image
                            entry['image'] = None if not image else {'name': image.name, 'path': bpy.path.abspath(image.filepath),
                                'packed': bool(image.packed_file), 'file_exists': bool(image.packed_file) or os.path.isfile(bpy.path.abspath(image.filepath))}
                        if node.type == 'BSDF_PRINCIPLED':
                            entry['inputs'] = {s.name: (vector(s.default_value) if hasattr(s.default_value, '__len__') else float(s.default_value))
                                               for s in node.inputs if s.name in ('Base Color', 'Metallic', 'Roughness', 'Alpha')}
                        nodes.append(entry)
                    links = [{'from_node': l.from_node.name, 'from_socket': l.from_socket.name,
                              'to_node': l.to_node.name, 'to_socket': l.to_socket.name} for l in mat.node_tree.links]
                materials.append({'name': mat.name, 'use_nodes': mat.use_nodes, 'diffuse_color': vector(mat.diffuse_color), 'nodes': nodes, 'links': links})
            result['result'] = {'object_id': payload['object_id'], 'materials': materials}
            result['limitations'].append('Material appearance also depends on procedural nodes, lighting, view and color management; no image node does not imply no texture.')
        elif op == 'measure_relation':
            a, b = obj_for(payload['object_id']), obj_for(payload['other_id'])
            abox, bbox = bounds(a), bounds(b)
            if abox is None or bbox is None:
                raise ValueError('Unsupported relation: one or both objects have no supported geometric bounds')
            alo, ahi = abox; blo, bhi = bbox
            separation = [max(blo[i]-ahi[i], alo[i]-bhi[i], 0.0) for i in range(3)]
            result['result'] = {'object_ids': [payload['object_id'], payload['other_id']], 'frame': scene.frame_current,
                                'view_layer': layer.name, 'coordinate_system': 'world axes',
                                'units': {'system': scene.unit_settings.system, 'scale_length': scene.unit_settings.scale_length},
                                'method': 'evaluated object world AABB', 'aabb': [{'min': alo, 'max': ahi}, {'min': blo, 'max': bhi}],
                                'aabb_axis_separation': vector(separation), 'aabb_distance_lower_bound': round(math.sqrt(sum(s*s for s in separation)), 6),
                                'aabb_overlap': all(s == 0 for s in separation), 'surface_contact': 'unknown', 'mesh_intersection': 'unknown'}
            result['limitations'].append('AABB overlap does not establish mesh penetration; box distance is not exact surface separation.')
        elif op in ('render_view', 'render_closeup'):
            view = payload.get('view', 'closeup')
            original_camera = scene.camera.name if scene.camera else None
            if view != 'camera':
                selected = [obj_for(payload['object_id'])] if op == 'render_closeup' else [o for o in objects if o.type == 'MESH' and not o.hide_render]
                if not selected:
                    raise ValueError('No suitable object for diagnostic camera')
                boxes = [bounds(obj) for obj in selected]
                low = [min(b[0][i] for b in boxes) for i in range(3)]
                high = [max(b[1][i] for b in boxes) for i in range(3)]
                center = Vector([(low[i] + high[i])/2 for i in range(3)])
                radius = max((high[i]-low[i] for i in range(3)), default=1.0)
                radius = max(radius, 0.1)
                direction = {'overview': Vector((1, -1, 0.9)), 'side': Vector((1, 0, 0.15)),
                             'top': Vector((0, 0, 1)), 'closeup': Vector((1, -1, 0.65))}[view].normalized()
                camera_data = bpy.data.cameras.new('inspection_camera')
                camera = bpy.data.objects.new('inspection_camera', camera_data)
                scene.collection.objects.link(camera)
                camera.location = center + direction * radius * 2.4
                camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
                camera_data.type = 'ORTHO'; camera_data.ortho_scale = radius * 1.65
                scene.camera = camera
            elif not scene.camera:
                raise ValueError('Student scene has no active camera')
            bpy.context.view_layer.update()
            original_device = scene.cycles.device if scene.render.engine == 'CYCLES' else None
            if scene.render.engine == 'CYCLES':
                scene.cycles.device = 'CPU'
            scene.render.threads_mode = 'FIXED'; scene.render.threads = 4
            scene.render.image_settings.file_format = 'PNG'
            scene.render.filepath = payload['image']
            bpy.ops.render.render(write_still=True)
            if not os.path.isfile(payload['image']):
                raise RuntimeError('Render produced no image')
            result['result'] = {'image': payload['image'], 'view': view, 'diagnostic': view != 'camera',
                                'original_camera': original_camera, 'render_camera': scene.camera.name,
                                'camera_matrix': [vector(row) for row in scene.camera.matrix_world],
                                'camera_type': scene.camera.data.type, 'render_engine': scene.render.engine,
                                'resolution': [scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage],
                                'changes': (['temporary camera'] if view != 'camera' else []) + (['Cycles device forced to CPU'] if scene.render.engine == 'CYCLES' else []),
                                'original_cycles_device': original_device, 'render_device': 'CPU' if scene.render.engine == 'CYCLES' else 'engine default',
                                'lighting_and_color_management': 'student scene settings retained'}
            result['limitations'].append('Image paths are rebased in the temporary copy; relative linked libraries and other external resources may not load as in the original scene.')
            if view != 'camera':
                result['limitations'].append('Diagnostic view may be occluded; no objects were silently hidden or removed.')
        else:
            raise ValueError('Unknown operation')
    except Exception as error:
        result.update(status='error', error=str(error))
    with open(payload['child_result'], 'w') as out:
        json.dump(result, out, indent=2, ensure_ascii=False)


if __name__ == '__main__':
    if '--' in sys.argv:
        blender_main(json.loads(sys.argv[sys.argv.index('--') + 1]))
    else:
        sys.exit(main())
