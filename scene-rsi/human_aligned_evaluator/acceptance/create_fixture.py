"""Synthetic engineering facts only; no human quality labels or target GT."""
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector

out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=2,location=(0,0,1));a=bpy.context.object;a.name='TransformedMesh';a.scale=(2,.5,1);a.rotation_euler.z=math.pi/4
mod=a.modifiers.new('EvaluatedBevel','BEVEL');mod.width=.1;mod.segments=2
mat=bpy.data.materials.new('ProceduralAndMissingResource');mat.use_nodes=True;tree=mat.node_tree
noise=tree.nodes.new('ShaderNodeTexNoise');tree.links.new(noise.outputs['Color'],tree.nodes.get('Principled BSDF').inputs['Base Color'])
image=bpy.data.images.new('MissingResource',width=4,height=4);image.source='FILE';image.filepath='/not_provided/missing_texture.png'
tex=tree.nodes.new('ShaderNodeTexImage');tex.image=image;a.data.materials.append(mat)
bpy.ops.mesh.primitive_cube_add(size=1,location=(8,0,1));b=bpy.context.object;b.name='SeparatedMesh'
collection=bpy.data.collections.new('InstanceSource');source=bpy.data.objects.new('InstanceMesh',b.data.copy());collection.objects.link(source)
instance=bpy.data.objects.new('CollectionInstance',None);bpy.context.scene.collection.objects.link(instance);instance.instance_type='COLLECTION';instance.instance_collection=collection;instance.location=(-5,0,1)
data=bpy.data.cameras.new('Camera');camera=bpy.data.objects.new('Camera',data);bpy.context.scene.collection.objects.link(camera);camera.location=(13,-15,12);camera.rotation_euler=(Vector((1,0,1))-camera.location).to_track_quat('-Z','Y').to_euler();bpy.context.scene.camera=camera
ld=bpy.data.lights.new('Area','AREA');light=bpy.data.objects.new('Area',ld);bpy.context.scene.collection.objects.link(light);light.location=(1,-4,8);ld.energy=700;ld.shape='DISK';ld.size=6
s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=4;s.cycles.device='CPU';s.render.resolution_x=128;s.render.resolution_y=96;s.render.resolution_percentage=100;s.world=bpy.data.worlds.new('World');s.world.color=(.3,.3,.3)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'fixture.blend'))
s.camera=None;bpy.ops.wm.save_as_mainfile(filepath=str(out/'no_camera.blend'))
