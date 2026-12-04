import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
s.render.threads_mode='FIXED'; s.render.threads=8
s.cycles.samples=32
s.cycles.use_denoising=True

def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal
 return m
wall=mat('Warm pale plaster',(.57,.44,.39),.85)
white=mat('Ivory painted trim',(.8,.81,.79),.45)
top=mat('Charcoal tabletops',(.075,.073,.069),.58)
pale=mat('Pale gray tabletop region',(.54,.53,.49),.5)
chrome=mat('Brushed metal',(.5,.52,.51),.24,.78)
seat=mat('Gray molded chair shell',(.19,.19,.175),.48)
wheel=mat('Caster rubber',(.065,.069,.065),.55)
floor=mat('Polished dark floor',(.028,.023,.022),.12,.18)
shade=mat('Warm linen lamp shade',(.55,.51,.43),.8)
def box(n,loc,dim,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object;o.name=n;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('Soft edges','BEVEL');mod.width=bevel;mod.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a);bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
box('Reflective floor',(0,0,-.08),(24,26,.15),floor)
box('Back wall',(0,5.6,4.3),(20,.15,8.6),wall)
box('Left wall',(-4.65,-1,4.3),(.15,13.3,8.6),wall)
box('Back baseboard',(0,5.48,.18),(12.2,.08,.25),white)
box('Left baseboard',(-4.55,-1,.18),(.08,13,.25),white)
# subtle floor joints
joint=mat('Floor seams',(.016,.014,.013),.25)
# Keep floor divisions subordinate to reflected furniture.
for x in range(-6,9):box('Fine tile division',(x,-1,-.004),(.002,20,.002),joint)
for y in range(-10,6,2):box('Fine tile division',(0,y,-.004),(20,.002,.002),joint)

def table(x,y,p=False):
 w=2.85;d=1.03;h=1.78
 box('Thin rectangular desktop',(x,y,h),(w,d,.065),top,.012)
 if p:box('Pale foreground surface',(x,y-.17,h+.034),(w,.68,.006),pale)
 for dx in [-w/2+.12,w/2-.12]:
  for dy in [-d/2+.08,d/2-.08]:rod('Slender table leg',(x+dx,y+dy,.04),(x+dx,y+dy,h-.03),.025,chrome)

def chair(x,y,ang):
 # shell local front negative Y, back positive Y; continuously swept rounded seat and back
 verts=[];faces=[]
 profile=[(-.48,.93),(-.35,.89),(-.12,.88),(.12,.9),(.29,.99),(.36,1.17),(.40,1.43),(.43,1.67),(.42,1.78)]
 N=12
 for k,(yy,z) in enumerate(profile):
  width=.48 if k<6 else .46-(k-6)*.025
  for j in range(N+1):
   u=-1+2*j/N; xx=u*width
   zz=z+.085*u*u if k<5 else z-.05*u*u
   verts.append((xx,yy,zz))
 for k in range(len(profile)-1):
  for j in range(N):a=k*(N+1)+j;faces.append((a,a+1,a+N+2,a+N+1))
 mesh=bpy.data.meshes.new('Continuous curved shell');mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new('Molded seat and back',mesh);bpy.context.collection.objects.link(o);o.data.materials.append(seat)
 sub=o.modifiers.new('Rounded shell','SUBSURF');sub.levels=2
 sol=o.modifiers.new('Shell thickness','SOLIDIFY');sol.thickness=.035
 bev=o.modifiers.new('Rounded rim','BEVEL');bev.width=.018;bev.segments=3
 for p in mesh.polygons:p.use_smooth=True
 o.location=(x,y,0);o.rotation_euler[2]=ang
 rod('Seat support',(x,y,.25),(x,y,.9),.055,chrome)
 for i in range(5):
  a=ang+i*2*math.pi/5;ex=x+.44*math.cos(a);ey=y+.44*math.sin(a)
  rod('Five star base spoke',(x,y,.29),(ex,ey,.18),.033,chrome)
  rod('Caster fork',(ex,ey,.12),(ex,ey,.19),.025,chrome)
  a1=(ex-.045*math.cos(a+math.pi/2),ey-.045*math.sin(a+math.pi/2),.095);a2=(ex+.045*math.cos(a+math.pi/2),ey+.045*math.sin(a+math.pi/2),.095)
  rod('Caster wheel',a1,a2,.075,wheel)
for row,y in enumerate([-2.85,-.60,1.65]):
 for col,x in enumerate([-2.25,.70,3.65]):
  table(x,y,p=(row==0 and col==2))
  chair(x+.12,y-.94,math.pi if not (row==0 and col==0) else 2.15)
# leftmost foreground profile orientation
# cabinets behind furniture
for x in [-4.0,5.1]:
 box('White storage cabinet',(x,3.6,1.05),(1.08,.53,2.1),white,.018)
 for dx in [-.26,.26]:
  box('Raised cabinet door',(x+dx,3.315,1.08),(.49,.035,1.94),white,.008)
  box('Door handle',(x+dx+(.16 if dx<0 else -.16),3.28,1.08),(.025,.025,.18),chrome,.008)
for x in [-3.7,5.75]:
 rod('Lamp stem',(x,4,.04),(x,4,2.75),.023,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.34,radius2=.23,depth=.52,location=(x,4,2.85));bpy.context.object.name='Tapered floor lamp shade';bpy.context.object.data.materials.append(shade)
 rod('Lamp foot',(x,4,.025),(x,4,.065),.23,chrome)

def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Broad soft ceiling illumination',(0,-1,7),1700,8,(0,0,0))
area('Front window softbox',(-3,-6,5),1100,6,(0,1,1))
s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.55,.51,.47,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.35
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
