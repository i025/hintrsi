import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal
 return m
wall=mat('warm plaster',(0.57,.46,.40),.85); white=mat('painted ivory',(0.78,.79,.77),.43); top=mat('charcoal desk laminate',(.075,.073,.070),.48); chrome=mat('polished steel',(.48,.52,.54),.22,.85); chairmat=mat('taupe molded chair',(.135,.132,.122),.43); rubber=mat('caster rubber',(.045,.048,.046),.6); shade=mat('linen lampshade',(.48,.45,.38),.8); floor=mat('dark glossy floor',(.085,.063,.052),.09,.25)
def cube(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object;o.name=n;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('soft edges','BEVEL');mod.width=bevel;mod.segments=3;o.modifiers.new('normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 a,b=Vector(a),Vector(b);d=b-a;bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=d.length,location=(a+b)/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('floor',(0,0,-.06),(25,25,.12),floor)
cube('left wall',(-4.75,0,3.5),(.15,22,7),wall);cube('back wall',(1,5.25,3.5),(11.5,.15,7),wall)
cube('left baseboard',(-4.65,0,.16),(.09,22,.24),white);cube('back baseboard',(1,5.14,.16),(11.5,.09,.24),white)
for y in [-1.5,.85,3.05]:
 for x in [-1.9,0.4,3.2]:
  cube('thin rectangular desktop',(x,y,1.52),(2.25 if x < 0 else 2.72,.94,.065),top,.008)
  for dx in ([-1.02,1.02] if x < 0 else [-1.25,1.25]):
   for dy in [-.36,.36]:rod('slender light desk leg',(x+dx,y+dy,.03),(x+dx,y+dy,1.49),.026,white)
  cube('under desk rail',(x,y+.32,1.39),(2.5,.035,.11),white)
# curved continuous molded shell with rounded plan corners

def chair(x,y,angle):
 def tr(p):
  a=angle;u,v,z=p;return (x+u*math.cos(a)-v*math.sin(a),y+u*math.sin(a)+v*math.cos(a),z)
 # front seat to upright rear, smoothly curved profile
 profile=[(.40,.87),(.30,.845),(.10,.83),(-.13,.84),(-.30,.90),(-.39,1.04),(-.44,1.28),(-.48,1.52),(-.46,1.66)]
 verts=[];N=14
 for j,(v,z) in enumerate(profile):
  width=.40 if j<6 else (.39 if j<8 else .33)
  for i in range(N+1):
   t=-1+2*i/N; verts.append(tr((width*t,v+(.045*t*t if j<4 else .065*t*t),z+.045*t*t)))
 faces=[]
 for j in range(len(profile)-1):
  for i in range(N):a=j*(N+1)+i;faces.append((a,a+1,a+N+2,a+N+1))
 me=bpy.data.meshes.new('formed shell mesh');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('continuous curved chair shell',me);s.collection.objects.link(o);o.data.materials.append(chairmat)
 mod=o.modifiers.new('smooth shell','SUBSURF');mod.levels=2;mod=o.modifiers.new('shell thickness','SOLIDIFY');mod.thickness=.035
 for p in me.polygons:p.use_smooth=True
 rod('chair lift column',tr((0,0,.23)),tr((0,0,.84)),.047,chrome)
 for k in range(5):
  a=2*math.pi*k/5;u=.43*math.cos(a);v=.43*math.sin(a)
  rod('five star base',tr((0,0,.27)),tr((u,v,.18)),.033,chrome)
  rod('caster stem',tr((u,v,.12)),tr((u,v,.20)),.022,chrome)
  pos=tr((u,v,.095));bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=1,location=pos);ob=bpy.context.object;ob.name='caster wheel';ob.scale=(.075,.045,.075);ob.data.materials.append(rubber)
for x in [-1.9,0.4,3.2]:
 chair(x,-2.45,-.22)
 chair(x,1.48,math.pi)
 chair(x,3.68,math.pi)
for x in [-4.13,4.05]:
 cube('white tall cabinet',(x,2.45,1.03),(.78,.44,2.06),white,.012)
 for dx in [-.19,.19]:
  cube('cabinet inset door',(x+dx,2.205,1.04),(.35,.035,1.95),white,.008)
  rod('small cabinet handle',(x+dx+(.12 if dx<0 else -.12),2.17,.96),(x+dx+(.12 if dx<0 else -.12),2.17,1.08),.012,chrome)
for x in [-3.8,3.95]:
 y=3.24;rod('lamp stem',(x,y,.08),(x,y,2.57),.025,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.23,depth=.045,location=(x,y,.04));bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.27,radius2=.17,depth=.46,location=(x,y,2.62));bpy.context.object.name='tapered linen shade';bpy.context.object.data.materials.append(shade)
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('large soft window',(-3,-4,6),1500,5,(0,1,0));area('ceiling bounce',(2,1,6),650,4,(0,1,0))
# Reposition the editable room assembly, leaving the initialized camera untouched.
for ob in s.objects:
 if ob.type == 'MESH':
  ob.location.x += .95
  ob.location.y -= 1.35
p=floor.node_tree.nodes.get('Principled BSDF')
p.inputs['Base Color'].default_value=(.014,.010,.008,1)
p.inputs['Roughness'].default_value=.055
p.inputs['Metallic'].default_value=.45
s.world.color=(.25,.25,.25)
s.render.filepath='/app/final.png';s.render.threads_mode='FIXED';s.render.threads=8
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
