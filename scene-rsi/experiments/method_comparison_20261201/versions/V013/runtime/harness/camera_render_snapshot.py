"""Record or compare the formal camera and render settings of a student scene.

Run inside Blender after opening a saved scene. Diagnostic cameras remain in the
scene and are not compared; only the active formal camera is considered.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy


def values(obj, names):
    return {name: getattr(obj, name) for name in names if hasattr(obj, name)}


def settings():
    scene = bpy.context.scene
    camera = scene.camera
    if camera is None or camera.type != 'CAMERA':
        raise ValueError('The saved scene has no active formal camera.')
    evaluated = camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = evaluated.data
    result = {
        'camera': {
            'matrix_world': [list(row) for row in evaluated.matrix_world],
            'optics': values(data, ['type', 'lens', 'sensor_width', 'sensor_height', 'sensor_fit',
                                    'ortho_scale', 'shift_x', 'shift_y', 'clip_start', 'clip_end']),
            'depth_of_field': values(data.dof, ['use_dof', 'focus_distance', 'aperture_fstop',
                                                 'aperture_blades', 'aperture_rotation', 'aperture_ratio']),
        },
        'render': values(scene.render, ['engine', 'resolution_x', 'resolution_y', 'resolution_percentage',
                                        'pixel_aspect_x', 'pixel_aspect_y', 'film_transparent',
                                        'filter_size', 'dither_intensity', 'use_compositing',
                                        'use_sequencer']),
        'image': values(scene.render.image_settings, ['file_format', 'color_mode', 'color_depth']),
        'view': values(scene.view_settings, ['view_transform', 'look', 'exposure', 'gamma']),
        'display': values(scene.display_settings, ['display_device']),
    }
    focus = data.dof.focus_object
    if focus:
        focus = focus.evaluated_get(bpy.context.evaluated_depsgraph_get())
        result['camera']['focus_object_matrix_world'] = [list(row) for row in focus.matrix_world]
    else:
        result['camera']['focus_object_matrix_world'] = None
    if scene.render.engine == 'CYCLES':
        result['cycles'] = values(scene.cycles, ['samples', 'use_denoising', 'use_adaptive_sampling',
                                                  'adaptive_threshold', 'seed', 'use_animated_seed',
                                                  'max_bounces', 'diffuse_bounces', 'glossy_bounces',
                                                  'transmission_bounces', 'volume_bounces',
                                                  'transparent_max_bounces', 'sample_clamp_direct',
                                                  'sample_clamp_indirect', 'device'])
    return result


def differences(expected, actual, path=''):
    if isinstance(expected, dict) and isinstance(actual, dict):
        result = []
        for key in sorted(expected.keys() | actual.keys()):
            name = path + '.' + key if path else key
            if key not in expected or key not in actual:
                result.append({'field': name, 'expected': expected.get(key), 'actual': actual.get(key)})
            else:
                result.extend(differences(expected[key], actual[key], name))
        return result
    if isinstance(expected, list) and isinstance(actual, list) and len(expected) == len(actual):
        return [difference for index, (a, b) in enumerate(zip(expected, actual))
                for difference in differences(a, b, f'{path}[{index}]')]
    if isinstance(expected, (int, float)) and not isinstance(expected, bool) and isinstance(actual, (int, float)) and not isinstance(actual, bool):
        same = math.isclose(expected, actual, rel_tol=1e-6, abs_tol=1e-6)
    else:
        same = expected == actual
    return [] if same else [{'field': path, 'expected': expected, 'actual': actual}]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['snapshot', 'compare'])
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--student-baseline', type=Path)
    parser.add_argument('--snapshot', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    scene_file = Path(bpy.data.filepath).resolve()
    current = settings()
    if args.mode == 'snapshot':
        if not args.student_baseline:
            parser.error('snapshot requires --student-baseline')
        baseline = args.student_baseline.resolve()
        if baseline / 'workspace' not in scene_file.parents:
            raise ValueError('Open a scene in the student baseline workspace.')
        run = json.loads((baseline / 'run.json').read_text())
        session = json.loads((baseline / 'inputs/session.json').read_text())
        if session['role'] != 'student':
            raise ValueError('The baseline must be a recorded student session.')
        record = {'kind': 'student_camera_render_snapshot', 'source': {
            'student_run': str(baseline), 'run_id': run['run_id'],
            'scene_file': str(scene_file), 'reference_source': run.get('reference_source'),
            'hint_used': bool(run.get('hint')), 'checkpoint_source': run.get('checkpoint_source'),
            'note': 'The source is a recorded student workspace; provenance must still be checked against the actual session inputs.'},
            'settings': current}
        code = 0
    else:
        if not args.snapshot:
            parser.error('compare requires --snapshot')
        frozen = json.loads(args.snapshot.read_text())
        changes = differences(frozen['settings'], current)
        record = {'kind': 'student_camera_render_comparison', 'snapshot': str(args.snapshot.resolve()),
                  'scene_file': str(scene_file), 'matches': not changes, 'differences': changes,
                  'note': 'Only the listed saved active-camera and render properties are compared. Other scene settings and the actual rendering of the delivered image are not verified.'}
        code = 2 if changes else 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'output': str(args.output), 'mode': args.mode,
                      'matches': record.get('matches')}, ensure_ascii=False))
    return code


if __name__ == '__main__':
    sys.exit(main())
