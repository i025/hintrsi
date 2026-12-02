import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(4)
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal;return m
wall=mat('Warm pale plaster',(.59,.47,.41),.85); white=mat('Ivory painted metal',(.77,.78,.74),.32); top=mat('Charcoal laminate',(.075,.071,.067),.52); chrome=mat('Brushed chrome',(.48,.53,.54),.24,.8); shell=mat('Grey molded chair',(.065,.062,.057),.47); rubber=mat('Caster rubber',(.045,.049,.047),.6); floor=mat('Polished dark brown floor',(.022,.014,.011),.055); shade=mat('Taupe fabric',(.46,.42,.34),.85)
def cube(n,loc,dim,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL');mod.width=bev;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a);bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma);return o
cube('Reflective floor',(0,0,-.08),(22,24,.16),floor)
cube('Back wall',(0,9.2,3.5),(19,.18,7),wall);cube('Left wall',(-5.1,1,3.5),(.18,16.5,7),wall)
cube('Left baseboard',(-4.98,-1,.14),(.07,12.5,.22),white);cube('Back baseboard',(0,5.08,.14),(10,.07,.22),white)
# three rows of three individual desks
for y in [-3.25,-.35,2.5]:
 for x in [-2.7,0,2.7]:
  cube('Thin dark desk surface',(x,y,1.58),(2.62,.94,.065),top,.012)
  for dx in [-1.17,1.17]:
   for dy in [-.35,.35]:
    rod('White tubular desk leg',(x+dx,y+dy,.05),(x+dx,y+dy,1.55),.027,white)
   rod('Desk side rail',(x+dx,y-.35,1.40),(x+dx,y+.35,1.40),.025,white)
  rod('Desk rear frame',(x-1.17,y+.35,1.40),(x+1.17,y+.35,1.40),.025,white)
def chair(x,y,ang):
 def p(a,b,z):return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 # continuous curved shell using cross sections, back at local negative y
 verts=[];faces=[]
 sections=[(-.43,1.61,.31),(-.40,1.67,.33),(-.34,1.64,.35),(-.28,1.24,.37),(-.21,1.02,.38),(-.08,.94,.39),(.20,.94,.39),(.36,.98,.34)]
 for yy,z,w in sections:
  for j in range(13):
   u=(j/12*2-1);verts.append(p(u*w,yy,z+.055*u*u))
 for i in range(len(sections)-1):
  for j in range(12):
   a=i*13+j;faces.append((a,a+1,a+14,a+13))
 me=bpy.data.meshes.new('Curved molded seat mesh');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('One piece sculpted chair seat',me);bpy.context.collection.objects.link(o);o.data.materials.append(shell)
 mod=o.modifiers.new('Smooth shell','SUBSURF');mod.levels=2;mod=o.modifiers.new('Shell thickness','SOLIDIFY');mod.thickness=.035
 for f in me.polygons:f.use_smooth=True
 rod('Gas lift',p(0,0,.23),p(0,0,.91),.045,chrome)
 for i in range(5):
  a=i*math.tau/5;ex=.43*math.cos(a);ey=.43*math.sin(a)
  rod('Five star chrome base',p(0,0,.28),p(ex,ey,.16),.032,chrome)
  rod('Wheel fork',p(ex,ey,.10),p(ex,ey,.18),.022,chrome)
  o=rod('Caster',p(ex-.045,ey,.078),p(ex+.045,ey,.078),.070,rubber)
for y in [-3.25,-.35,2.5]:
 for x in [-2.7,0,2.7]:chair(x,y-.88, math.pi if y>-1 else .1)
# narrow white cupboards on either side at back
for x in [-4.25,4.25]:
 y=2.65
 cube('White storage cabinet',(x,y,.99),(1.03,.48,1.98),white,.018)
 for dx in [-.245,.245]:
  cube('Inset cabinet door',(x+dx,y-.255,1.0),(.46,.035,1.86),white,.012)
  rod('Cabinet handle',(x+dx+(-.14 if dx>0 else .14),y-.29,.91),(x+dx+(-.14 if dx>0 else .14),y-.29,1.05),.009,chrome)
for x in [-4.1,4.9]:
 y=3.5
 rod('Floor lamp stem',(x,y,.06),(x,y,2.75),.024,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.22,depth=.035,location=(x,y,.035));bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.31,radius2=.21,depth=.48,location=(x,y,2.72));bpy.context.object.name='Tapered fabric lampshade';bpy.context.object.data.materials.append(shade)
# broad soft room illumination
s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.65,.60,.55,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.45
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large ceiling softbox',(0,-1,6),1100,7,(0,0,0));area('Front window soft light',(-3,-6,4),650,5,(0,1,1))
s.render.threads_mode='FIXED';s.render.threads=8;s.cycles.samples=40;s.cycles.use_denoising=True
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
