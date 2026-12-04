import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(4)
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal;return m
wall=mat('warm pale plaster',(.59,.47,.42),.85); trim=mat('white painted trim',(.79,.8,.77),.4); top=mat('charcoal desktop',(.075,.073,.069),.65); shell=mat('dark grey molded chairs',(.12,.12,.112),.5);chrome=mat('brushed chrome',(.48,.53,.54),.23,.8); rubber=mat('caster rubber',(.045,.048,.045),.7); shade=mat('linen shades',(.52,.48,.39),.85)
floor=mat('polished dark brown floor',(.032,.022,.018),.065,.15)
def cube(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('soft edges','BEVEL');mod.width=bevel;mod.segments=2;o.modifiers.new('normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,vertices=16):
 a,b=Vector(a),Vector(b);d=b-a;bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=d.length,location=(a+b)/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('reflective floor',(0,0,-.09),(24,25,.18),floor)
cube('back wall',(0,5.3,3.5),(18,.16,7),wall);cube('left wall',(-5.3,-1,3.5),(.16,13,7),wall)
cube('back skirting',(0,5.17,.19),(10.6,.08,.28),trim);cube('left skirting',(-5.17,-1,.19),(.08,13,.28),trim)
cube('left chair rail',(-5.16,-1,.72),(.08,13,.09),trim)
# tables
for row,y in enumerate([-2.15,.25,2.65]):
 for col,x in enumerate([-3.05,-.05,2.95]):
  cube('thin dark rectangular tabletop',(x,y,1.62),(2.93,1.04,.065),top,.015)
  for dx in [-1.32,1.32]:
   for dy in [-.39,.39]:cyl('slender pale table leg',(x+dx,y+dy,.045),(x+dx,y+dy,1.59),.035,trim)
  cyl('under table rail',(x-1.32,y,1.48),(x+1.32,y,1.48),.025,chrome)
# smooth molded armless chair assemblies
# local front negative y; back +y
def chair(x,y,ang):
 def tr(p):
  xx,yy,z=p;return (x+xx*math.cos(ang)-yy*math.sin(ang),y+xx*math.sin(ang)+yy*math.cos(ang),z)
 # shell sweeps seat into curved rising back
 sections=[(-.45,.88,.39),(-.32,.85,.46),(-.06,.84,.48),(.20,.88,.47),(.34,1.01,.45),(.39,1.27,.43),(.44,1.57,.39),(.43,1.68,.33)]
 verts=[]
 for yy,z,w in sections:
  for j in range(9):
   u=(j/8*2-1);verts.append(tr((w*u,yy,z+max(0,z-1.0)*.4+.065*u*u)))
 faces=[]
 for k in range(len(sections)-1):
  for j in range(8):a=k*9+j;faces.append((a,a+1,a+10,a+9))
 me=bpy.data.meshes.new('molded shell');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('curved seat and backrest',me);bpy.context.collection.objects.link(o);o.data.materials.append(shell)
 for p in me.polygons:p.use_smooth=True
 sub=o.modifiers.new('smooth molded form','SUBSURF');sub.levels=2;sol=o.modifiers.new('shell thickness','SOLIDIFY');sol.thickness=.035
 cyl('chair piston',tr((0,0,.23)),tr((0,0,.84)),.055,chrome)
 for i in range(5):
  a=i*2*math.pi/5+.3;xx=.43*math.cos(a);yy=.43*math.sin(a)
  cyl('five star base',tr((0,0,.27)),tr((xx,yy,.19)),.033,chrome)
  cyl('caster fork',tr((xx,yy,.19)),tr((xx,yy,.1)),.035,chrome)
  cyl('caster wheel',tr((xx-.045,yy,.08)),tr((xx+.045,yy,.08)),.073,rubber)
for y in [.25,2.65]:
 for x in [-3.05,-.05,2.95]:chair(x,y+.68,math.pi)
for x in [-3.05,-.05,2.95]:chair(x,-2.85,math.pi+(.35 if x<0 else -.15))
# tall white cabinets at both sides
for x in [-4.65,4.85]:
 y=2.1
 cube('white storage cabinet',(x,y,1.05),(.9,.55,2.1),trim,.025)
 for dx in [-.215,.215]:
  cube('inset cabinet door',(x+dx,y-.294,1.06),(.405,.035,1.96),trim,.012)
  cube('door inset panel',(x+dx,y-.318,1.13),(.32,.018,1.68),trim,.008)
  cyl('cabinet pull',(x+dx+(.12 if dx<0 else -.12),y-.35,.9),(x+dx+(.12 if dx<0 else -.12),y-.35,1.02),.012,chrome)
# two floor lamps
for x in [-4.45,5.65]:
 y=3.5
 cyl('lamp weighted base',(x,y,.02),(x,y,.07),.23,chrome)
 cyl('lamp upright',(x,y,.07),(x,y,2.85),.021,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.32,radius2=.21,depth=.51,location=(x,y,2.76));bpy.context.object.name='tapered linen lampshade';bpy.context.object.data.materials.append(shade)
# bounded layout correction, without changing the initialized camera
for o in list(s.objects):
 if o.type=='MESH' and o.name not in ['reflective floor','back wall','left wall','back skirting','left skirting','left chair rail']:
  o.location.x += .9
  o.location.y -= .45
for name in ['left wall','left skirting','left chair rail']:
 s.objects[name].location.x += .9
# large diffuse room illumination
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('large soft ceiling',(-1,-1,6),1400,7,(0,1,0));area('front soft daylight',(1,-7,5),700,6,(0,1,1))
s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.55,.5,.46,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.35
s.render.threads_mode='FIXED';s.render.threads=8
s.cycles.samples=48
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
