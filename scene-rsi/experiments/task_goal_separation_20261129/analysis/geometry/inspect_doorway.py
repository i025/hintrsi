"""Read-only evaluator for the saved kitchen scene; not exposed to agents.

blender -b -t 1 --python inspect_doorway.py -- BASELINE.blend CANDIDATE.blend OUTPUT.json
The fixed sampled aperture comes from the original doorway and wall bounds.
This records geometric intersections, not an automatic success decision.
"""
import json
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def world_matrix(obj):
    # A disabled viewport object can have an unevaluated identity matrix_world.
    # Reconstruct the saved transform instead, without changing scene visibility.
    if not obj.visible_get():
        if obj.parent:
            return world_matrix(obj.parent) @ obj.matrix_parent_inverse @ obj.matrix_basis
        return obj.matrix_basis.copy()
    return obj.matrix_world.copy()


def bounds(obj):
    corners = [world_matrix(obj) @ Vector(corner) for corner in obj.bound_box]
    return [[min(c[i] for c in corners) for i in range(3)],
            [max(c[i] for c in corners) for i in range(3)]]


def describe(obj):
    data = obj.data
    return {
        'name': obj.name, 'type': obj.type,
        'parent': obj.parent.name if obj.parent else None,
        'hide_render': obj.hide_render, 'hide_viewport': obj.hide_viewport,
        'hide_in_view_layer': obj.hide_get(), 'visible_in_view_layer': obj.visible_get(),
        'bounds_world': bounds(obj),
        'mesh_vertices': len(data.vertices) if obj.type == 'MESH' else None,
        'mesh_polygons': len(data.polygons) if obj.type == 'MESH' else None,
        'materials': [slot.material.name if slot.material else None for slot in obj.material_slots],
    }


def objects():
    return {obj.name: describe(obj) for obj in bpy.context.scene.objects}


def stored_meshes():
    # Compare saved vertex positions and polygon membership directly, with no
    # hash or claim about evaluated effects or all scene attributes.
    return {obj.name: ([tuple(vertex.co) for vertex in obj.data.vertices],
                       [tuple(poly.vertices) for poly in obj.data.polygons])
            for obj in bpy.context.scene.objects if obj.type == 'MESH'}


def scene_info():
    scene = bpy.context.scene
    return {'object_count': len(scene.objects), 'camera': scene.camera.name if scene.camera else None,
            'resolution': [scene.render.resolution_x, scene.render.resolution_y,
                           scene.render.resolution_percentage], 'objects': objects()}


def make_trees():
    # Per-object queries do not use scene.ray_cast, which can exclude objects hidden
    # from the viewport. World-space evaluated geometry includes ordinary modifiers.
    depsgraph = bpy.context.evaluated_depsgraph_get()
    trees = []
    errors = []
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH':
            continue
        try:
            evaluated = obj.evaluated_get(depsgraph)
            mesh = evaluated.to_mesh()
            source = 'evaluated_mesh'
            matrix = world_matrix(obj)
            # Blender can return an empty evaluated mesh for an object disabled
            # in the viewport. Inspect its stored mesh instead, without changing
            # visibility. Its unevaluated modifiers remain an explicit limit.
            if not mesh or not mesh.vertices or not mesh.polygons:
                evaluated.to_mesh_clear()
                mesh = obj.data
                matrix = world_matrix(obj)
                source = 'stored_mesh_modifiers_not_evaluated'
            vertices = [matrix @ vertex.co for vertex in mesh.vertices]
            polygons = [tuple(poly.vertices) for poly in mesh.polygons]
            if vertices and polygons:
                trees.append((obj, BVHTree.FromPolygons(vertices, polygons), source))
            if source == 'evaluated_mesh':
                evaluated.to_mesh_clear()
        except (RuntimeError, ValueError) as exc:
            errors.append({'object': obj.name, 'error': str(exc)})
    return trees, errors


def intersections(trees, start, end):
    direction = end - start
    length = direction.length
    direction.normalize()
    hits = []
    for obj, tree, source in trees:
        # A forward and a reverse hit locate both sides where possible. The
        # pair does not claim to enumerate every surface of a complex mesh.
        object_hits = []
        for side, origin, ray in [('forward', start, direction), ('reverse', end, -direction)]:
            location, normal, face, distance = tree.ray_cast(origin, ray, length)
            if location is not None:
                object_hits.append({'side': side, 'location': list(location),
                                    'face': face, 'distance_from_ray_origin': distance})
        if object_hits:
            hits.append({'object': obj.name, 'type': obj.type, 'mesh_source': source,
                         'parent': obj.parent.name if obj.parent else None,
                         'hide_render': obj.hide_render, 'hide_viewport': obj.hide_viewport,
                         'hide_in_view_layer': obj.hide_get(),
                         'visible_in_view_layer': obj.visible_get(),
                         'intersections': object_hits})
    return hits


def main():
    baseline_path, candidate_path, output_path = sys.argv[sys.argv.index('--') + 1:]
    bpy.ops.wm.open_mainfile(filepath=baseline_path, load_ui=False)
    baseline = scene_info()
    baseline_meshes = stored_meshes()
    opening_min, opening_max = baseline['objects']['doorway']['bounds_world']
    wall_min, wall_max = baseline['objects']['back wall']['bounds_world']
    # Exclude perimeter and floor; rays cover the original wall thickness with
    # an additional margin on each side. Coordinates come from the seed scene.
    xfractions = (0.15, 0.325, 0.5, 0.675, 0.85)
    zfractions = (0.2, 0.5, 0.8)
    ymin = min(opening_min[1], wall_min[1]) - 0.20
    ymax = max(opening_max[1], wall_max[1]) + 0.20
    bpy.ops.wm.open_mainfile(filepath=candidate_path, load_ui=False)
    candidate = scene_info()
    candidate_meshes = stored_meshes()
    trees, errors = make_trees()
    rays = []
    for xf in xfractions:
        for zf in zfractions:
            x = opening_min[0] + xf * (opening_max[0] - opening_min[0])
            z = opening_min[2] + zf * (opening_max[2] - opening_min[2])
            start, end = Vector((x, ymin, z)), Vector((x, ymax, z))
            rays.append({'x_fraction': xf, 'z_fraction': zf,
                         'start': list(start), 'end': list(end),
                         'hits': intersections(trees, start, end)})
    before = baseline['objects']
    after = candidate['objects']
    common = sorted(before.keys() & after.keys())
    changed = {name: {'before': before[name], 'after': after[name]}
               for name in common if before[name] != after[name]}
    result = {
        'baseline_file': baseline_path, 'candidate_file': candidate_path,
        'opening_source': 'baseline doorway world bounding box; wall defines ray extent',
        'sampled_original_doorway_bounds': [opening_min, opening_max],
        'baseline': baseline, 'candidate': candidate,
        'objects_added': sorted(after.keys() - before.keys()),
        'objects_missing_from_scene': sorted(before.keys() - after.keys()),
        'objects_with_recorded_changes': changed,
        'objects_with_stored_mesh_changes': sorted(
            name for name in baseline_meshes.keys() & candidate_meshes.keys()
            if baseline_meshes[name] != candidate_meshes[name]),
        'queries': rays, 'query_errors': errors,
        'limitations': [
            'Object intersections include hidden objects and do not by themselves classify a door leaf as an obstruction.',
            'Sampling fifteen segments is not a complete volumetric, door-swing, collision or physical simulation.',
            'A changed or missing object is not automatically damage; stored mesh comparison excludes evaluated effects, node settings and other scene attributes.',
            'No visual-quality, camera-fidelity, preservation, or overall success verdict is inferred.',
            'If an object has no evaluated mesh, the stored mesh is used without applying modifiers; see mesh_source.',
            'Hidden objects use saved basis and parent transforms; constraints, drivers, parenting to bones and special dependency-graph effects may not be represented.',
            'Evaluated objects are inspected in the active view layer; special scene collection and modifier behavior may require additional review.',
        ],
    }
    with open(output_path, 'w', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print('WROTE_DOORWAY_INSPECTION', output_path)


if __name__ == '__main__':
    main()
