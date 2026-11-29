import bpy, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

# Independent application of the newly added SKILL.md algorithms.
def projection(scene, camera, points):
    inv = camera.matrix_world.inverted()
    out=[]
    for point in points:
        p=Vector(point); uv=world_to_camera_view(scene,camera,p)
        out.append((round(uv.x,5),round(uv.y,5),round(-(inv@p).z,5),0<=uv.x<=1 and 0<=uv.y<=1 and uv.z>0))
    return out

def edges(h,w,angles,d):
    n=math.hypot(*d)
    if w<=0 or n==0: raise ValueError('invalid hinge')
    x,y=d[0]/n,d[1]/n
    return [(round(h[0]+w*(x*math.cos(a)-y*math.sin(a)),5),round(h[1]+w*(x*math.sin(a)+y*math.cos(a)),5),h[2]) for a in angles]

cam_data=bpy.data.cameras.new('independent_camera'); cam=bpy.data.objects.new('independent_camera',cam_data); bpy.context.scene.collection.objects.link(cam); bpy.context.view_layer.update()
p=projection(bpy.context.scene,cam,[(0,0,-4),(0,0,4)]); e=edges((2,3,1),2,[0,math.pi/2],(0,3))
print('TEXT_SPATIAL',p,e,flush=True)
assert p==[(0.5,0.5,4.0,True),(0.5,0.5,-4.0,False)] and e==[(2.0,5.0,1),(0.0,3.0,1)]
for w,d in [(0,(1,0)),(1,(0,0))]:
    try: edges((0,0,0),w,[0],d)
    except ValueError: pass
    else: raise AssertionError('invalid hinge accepted')

mat=bpy.data.materials.new('independent_text_material'); mat.use_nodes=True
nodes=mat.node_tree.nodes; links=mat.node_tree.links
coord=nodes.new('ShaderNodeTexCoord'); mul=nodes.new('ShaderNodeVectorMath'); mul.operation='MULTIPLY'; mul.inputs[1].default_value=(2,3,4)
noise=nodes.new('ShaderNodeTexNoise'); noise.inputs['Distortion'].default_value=0.2
ramp=nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color=(0.1,0.2,0.3,1); ramp.color_ramp.elements[1].color=(0.8,0.7,0.6,1)
bsdf=nodes.get('Principled BSDF'); bsdf.inputs['Roughness'].default_value=0.4
for a,b in [(coord.outputs['Object'],mul.inputs[0]),(mul.outputs['Vector'],noise.inputs['Vector']),(noise.outputs['Fac'],ramp.inputs['Fac']),(ramp.outputs['Color'],bsdf.inputs['Base Color'])]: links.new(a,b)
actual={(l.from_node.bl_idname,l.from_socket.name,l.to_node.bl_idname,l.to_socket.name) for l in links}
expected={('ShaderNodeTexCoord','Object','ShaderNodeVectorMath','Vector'),('ShaderNodeVectorMath','Vector','ShaderNodeTexNoise','Vector'),('ShaderNodeTexNoise','Factor','ShaderNodeValToRGB','Factor'),('ShaderNodeValToRGB','Color','ShaderNodeBsdfPrincipled','Base Color')}
print('TEXT_MATERIAL',sorted(expected & actual),'users',mat.users,flush=True)
assert expected<=actual and mat.users==0 and abs(bsdf.inputs['Roughness'].default_value-0.4)<1e-5

# World-space downward rays on two independently authored horizontal triangles.
verts=[Vector((-5,-5,0)),Vector((5,-5,0)),Vector((5,5,0)),Vector((-5,5,0))]
tree=BVHTree.FromPolygons(verts,[(0,1,2,3)])
def classify(samples,trees,tol=0.01,margin=2):
    if not samples or not trees: return 'unknown',[]
    gaps=[]
    for v in samples:
        hits=[t.ray_cast(v+Vector((0,0,margin)),Vector((0,0,-1)),2*margin)[0] for t in trees]
        hits=[p for p in hits if p is not None]
        if not hits: return 'unknown',gaps
        gaps.append(v.z-max(p.z for p in hits))
    m=min(gaps)
    return ('possible penetration' if m < -tol else 'positive gap' if m > tol else 'near-zero sample'),gaps
cases=[classify([Vector((0,0,z))],[tree]) for z in (0.5,0,-0.1)] + [classify([Vector((9,0,0))],[tree])]
print('TEXT_SUPPORT',cases,flush=True)
assert [x[0] for x in cases]==['positive gap','near-zero sample','possible penetration','unknown']
assert all(abs(cases[i][1][0]-v)<1e-5 for i,v in enumerate((0.5,0,-0.1)))
print('TEXT_ALL_PASS',flush=True)
