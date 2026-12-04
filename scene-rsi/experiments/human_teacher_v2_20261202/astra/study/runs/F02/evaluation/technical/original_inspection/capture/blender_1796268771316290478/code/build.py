import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm blush plaster',(.57,.46,.40),.85); white=mat('Ivory enamel',(.8,.81,.78),.3); top=mat('Charcoal laminate',(.075,.072,.068),.5); shell=mat('Warm grey molded chair',(.115,.112,.103),.4); chrome=mat('Polished steel',(.48,.52,.53),.18,.85); rubber=mat('Caster rubber',(.055,.059,.057),.4); floor=mat('Glossy dark brown floor',(.045,.03,.023),.095,.3); shade=mat('Linen shade',(.51,.46,.36),.8)
def box(n,p,d,m,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=p); o=bpy.context.object; o.name=n; o.dimensions=d; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(m)
 if bevel: b=o.modifiers.new('Soft edges','BEVEL'); b.width=bevel;b.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,m):
 a,b=Vector(a),Vector(b); bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=(b-a).length,location=(a+b)/2); o=bpy.context.object;o.name=n;o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();o.data.materials.append(m);return o
box('Reflective floor',(0,0,-.06),(26,26,.12),floor)
box('Back wall',(0,5.3,4.5),(18,.15,9),wall)
box('Left wall',(-5.5,-1.5,4.5),(.15,13.6,9),wall)
box('Back skirting',(0,5.18,.15),(11,.07,.29),white)
box('Left skirting',(-5.38,-1.5,.15),(.07,13.6,.29),white)
# dark individual plank seams
for x in range(-11,12):
 box('Fine plank joint',(x*.65,0,.001),(.007,22,.002),top)
for row,y in enumerate([-2.25,.05,2.35]):
 for col,x in enumerate([-3.15,-.1,2.95]):
  box('Desk %d %d top'%(row,col),(x,y,1.48),(2.98,1.03,.075),top,.012)
  for dx in [-1.36,1.36]:
   for dy in [-.39,.39]:
    rod('Pale round table leg',(x+dx,y+dy,.03),(x+dx,y+dy,1.445),.033,white)
# one continuous gently curved molded shell, seat front towards +Y
def chair(x,y,angle):
 root=bpy.data.objects.new('Swivel chair assembly',None);s.collection.objects.link(root);root.location=(x,y,0);root.rotation_euler.z=angle
 def parent(o): o.parent=root;return o
 # cross section from seat front around back into backrest
 profile=[(.48,.86),(.35,.84),(.10,.83),(-.2,.85),(-.39,.94),(-.46,1.12),(-.48,1.40),(-.5,1.66),(-.49,1.75)]
 verts=[]; faces=[]
 for j,(yy,z) in enumerate(profile):
  width=.46 if j<5 else (.45 if j<7 else .40)
  for i in range(9):
   u=(i-4)/4; verts.append((u*width,yy+(.06*u*u if j>4 else 0),z+.055*u*u))
 for j in range(len(profile)-1):
  for i in range(8): a=j*9+i;faces.append((a,a+1,a+10,a+9))
 me=bpy.data.meshes.new('Molded shell mesh');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('Curved seat and back',me);s.collection.objects.link(o);o.data.materials.append(shell);parent(o)
 sub=o.modifiers.new('Rounded shell','SUBSURF');sub.levels=2; sol=o.modifiers.new('Shell thickness','SOLIDIFY');sol.thickness=.035
 for p in me.polygons:p.use_smooth=True
 parent(rod('Pneumatic stem',(0,0,.19),(0,0,.83),.045,chrome))
 parent(box('Seat mounting plate',(0,0,.80),(.32,.3,.06),rubber,.02))
 for i in range(5):
  a=i*2*math.pi/5;xx=.44*math.cos(a); yy=.44*math.sin(a)
  parent(rod('Five star spoke',(0,0,.25),(xx,yy,.16),.036,chrome));parent(rod('Caster fork',(xx,yy,.08),(xx,yy,.18),.024,chrome))
  o=rod('Caster wheel',(xx-.047,yy,.075),(xx+.047,yy,.075),.074,rubber);parent(o)
for row,y in enumerate([-3.25,-.9,1.45]):
 for col,x in enumerate([-3.15,-.1,2.95]): chair(x - (.65 if row==0 and col==1 else 0),y,[.75,.65,-.12][col] if row==0 else .08)
# tall white low storage cabinets at sides
for x,y in [(-4.85,1.3),(4.6,3.1)]:
 box('Storage cabinet',(x,y,.99),(1.02,.48,1.98),white,.015)
 for dx in [-.245,.245]:
  box('Inset cabinet door',(x+dx,y-.257,1.02),(.46,.035,1.84),white,.01)
  box('Door raised inner panel',(x+dx,y-.279,1.02),(.36,.018,1.66),white,.004)
for x,y in [(-4.45,2.15),(5.4,3.3)]:
 rod('Floor lamp pole',(x,y,.06),(x,y,2.65),.025,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.27,depth=.045,location=(x,y,.04));bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.30,radius2=.20,depth=.48,location=(x,y,2.7));bpy.context.object.name='Tapered linen lampshade';bpy.context.object.data.materials.append(shade)
# Bounded composition revision, keeping the initialized camera unchanged.
for o in list(s.objects):
 if o.type == 'CAMERA' or o.parent is not None: continue
 o.location.x = o.location.x*.78 + 1.35
 o.location.z *= .88
 o.scale.x *= .78
 o.scale.z *= .88
 if o.name.startswith('Fine plank joint'):
  o.data.materials.clear(); o.data.materials.append(floor)
top.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.032,.030,.028,1)
floor.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.018,.012,.009,1)
floor.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.065
wall.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.66,.52,.46,1)
# broad soft illumination
s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.65,.61,.57,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.65
ld=bpy.data.lights.new('Large window softbox','AREA');lo=bpy.data.objects.new('Large window softbox',ld);s.collection.objects.link(lo);lo.location=(-1,-4,6.8);ld.energy=1700;ld.shape='DISK';ld.size=7
s.render.threads_mode='FIXED';s.render.threads=8
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
