"""Blender-backed engineering tests; synthetic shapes are not visual labels."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'blender_tools.py'
BLENDER = os.environ.get('HAE_BLENDER', '/srv/lab-disks/disk2/users/xymo/environments/image-to-3d-harness/opt/blender-5.2.2-linux-x64/blender')
FIXTURE = '''
import bpy
from mathutils import Vector
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add(location=(0,0,0)); a = bpy.context.object; a.name = 'rotated_modified'; a.rotation_euler.z = 0.5
modifier = a.modifiers.new('array', 'ARRAY'); modifier.count = 2
mat = bpy.data.materials.new('material_with_missing_texture'); mat.use_nodes = True
node = mat.node_tree.nodes.new('ShaderNodeTexImage'); node.image = bpy.data.images.new('missing', 1, 1); node.image.filepath = '//missing-image.png'; node.image.source='FILE'
a.data.materials.append(mat)
bpy.ops.mesh.primitive_cube_add(location=(5,0,0)); b = bpy.context.object; b.name='separate'; b.hide_render = True
coll = bpy.data.collections.new('source_collection'); bpy.context.scene.collection.children.link(coll)
bpy.ops.mesh.primitive_cube_add(location=(0,5,0)); src=bpy.context.object; src.name='instance_source'; coll.objects.link(src)
inst=bpy.data.objects.new('collection_instance', None); bpy.context.scene.collection.objects.link(inst); inst.instance_type='COLLECTION'; inst.instance_collection=coll
bpy.ops.object.camera_add(location=(7,-7,6)); camera=bpy.context.object; camera.rotation_euler = (Vector((0,0,0))-camera.location).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.camera=camera
scene=bpy.context.scene; scene.render.engine='CYCLES'; scene.cycles.samples=1; scene.render.resolution_x=64; scene.render.resolution_y=64; scene.render.resolution_percentage=100
bpy.ops.wm.save_as_mainfile(filepath=__import__('sys').argv[-1])
'''


class BlenderToolsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='hae-test-')
        cls.root = Path(cls.tmp.name)
        fixture = cls.root / 'fixture.py'
        fixture.write_text(FIXTURE)
        cls.blend = cls.root / 'scene.blend'
        run = subprocess.run([BLENDER, '-b', '-t', '4', '--python', str(fixture), '--', str(cls.blend)], capture_output=True, text=True, timeout=90)
        if run.returncode or not cls.blend.exists():
            raise RuntimeError('Fixture failed: ' + run.stderr[-2000:] + run.stdout[-2000:])
        cls.original_scene_bytes = cls.blend.read_bytes()
        cls.env = dict(os.environ, HAE_BLENDER=BLENDER, HAE_VIEW_BUDGET_FILE=str(cls.root / 'budget.json'))
        cls.counter = 0
        scene = cls.call('inspect_scene')
        cls.ids = {o['name']: o['id'] for o in scene['result']['objects']}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def call(cls, operation, *args, blend=None):
        cls.counter += 1
        path = cls.root / ('result_%s.json' % cls.counter)
        run = subprocess.run([sys.executable, str(SCRIPT), '--blend', str(blend or cls.blend), '--output', str(path), operation, *args], env=cls.env, capture_output=True, text=True, timeout=120)
        if not path.exists():
            raise RuntimeError('No result JSON: ' + run.stderr)
        return json.loads(path.read_text())

    def test_scene_object_instance_and_evaluated_geometry(self):
        scene = self.call('inspect_scene')
        self.assertEqual(scene['status'], 'ok')
        self.assertGreaterEqual(scene['result']['evaluated_instance_count'], 1)
        self.assertTrue(next(o for o in scene['result']['objects'] if o['name'] == 'separate')['visibility']['hide_render'])
        obj = self.call('inspect_object', '--object-id', self.ids['rotated_modified'])
        self.assertEqual(obj['status'], 'ok')
        self.assertIn('ARRAY', obj['result']['geometry']['modifiers'])
        self.assertEqual(obj['result']['geometry']['vertices'], 16)
        self.assertEqual(obj['result']['geometry']['method'], 'evaluated dependency graph')

    def test_missing_texture_and_approximate_relation(self):
        material = self.call('inspect_material', '--object-id', self.ids['rotated_modified'])
        image = next(n['image'] for n in material['result']['materials'][0]['nodes'] if n['type'] == 'ShaderNodeTexImage')
        self.assertFalse(image['file_exists'])
        self.assertEqual(material['missing_image_resources'][0]['name'], 'missing')
        relation = self.call('measure_relation', '--object-id', self.ids['rotated_modified'], '--other-id', self.ids['separate'])
        self.assertGreater(relation['result']['aabb_distance_lower_bound'], 0)
        self.assertEqual(relation['result']['mesh_intersection'], 'unknown')
        camera_id = next(o['id'] for o in self.call('inspect_scene')['result']['objects'] if o['type'] == 'CAMERA')
        unsupported = self.call('measure_relation', '--object-id', camera_id, '--other-id', self.ids['separate'])
        self.assertEqual(unsupported['status'], 'error')
        self.assertIn('Unsupported', unsupported['error'])

    def test_invalid_object_and_missing_scene_are_errors(self):
        self.assertEqual(self.call('inspect_object', '--object-id', 'obj_nonexistent')['status'], 'error')
        self.assertEqual(self.call('inspect_scene', blend=self.root / 'missing.blend')['status'], 'error')

    def test_render_image_and_budget(self):
        budget = self.root / 'budget.json'
        budget.write_text(json.dumps({'used': 0, 'limit': 1}))
        image = self.root / 'diagnostic.png'
        result = self.call('render_closeup', '--object-id', self.ids['rotated_modified'], '--image', str(image))
        self.assertEqual(result['status'], 'ok', result)
        self.assertTrue(image.is_file())
        self.assertTrue(result['result']['diagnostic'])
        self.assertEqual(json.loads(budget.read_text())['used'], 1)
        exhausted = self.call('render_view', '--view', 'top', '--image', str(self.root / 'top.png'))
        self.assertEqual(exhausted['status'], 'error')
        self.assertIn('budget', exhausted['error'])
        budget.unlink()

    def test_timeout_and_render_failure(self):
        target = self.root / 'timeout.json'
        subprocess.run([sys.executable, str(SCRIPT), '--blend', str(self.blend), '--output', str(target), '--timeout', '0', 'inspect_scene'], env=self.env, capture_output=True, text=True, timeout=20)
        self.assertIn('timed out', json.loads(target.read_text())['error'])
        failure = self.call('render_closeup', '--object-id', 'obj_invalid', '--image', str(self.root / 'failure.png'))
        self.assertEqual(failure['status'], 'error')
        self.assertFalse((self.root / 'failure.png').exists())

    def test_input_scene_is_not_modified(self):
        self.call('inspect_object', '--object-id', self.ids['rotated_modified'])
        self.assertEqual(self.blend.read_bytes(), self.original_scene_bytes)

    def test_pagination(self):
        part = self.call('inspect_scene', '--limit', '1')
        self.assertEqual(len(part['result']['objects']), 1)
        self.assertEqual(part['result']['next_offset'], 1)


if __name__ == '__main__':
    unittest.main()
