import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(3)
def mat(n,c,r=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm pale blush plaster',(.57,.46,.405),.88)
white=mat('Ivory enamel',(.76,.77,.73),.3)
top=mat('Charcoal table laminate',(.035,.032,.030),.82)
top.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.12
chrome=mat('Polished chair metal',(.48,.52,.53),.2,.85)
plastic=mat('Warm grey chair shell',(.085,.080,.072),.48)
rubber=mat('Caster grey rubber',(.085,.09,.085),.58)
floor=mat('Dark glossy floor',(.018,.012,.009),.075)
shade=mat('Linen lampshades',(.55,.51,.43),.82)
def cube(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('Soft manufactured edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,verts=24):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('Reflective floor',(0,0,-.06),(30,30,.12),floor)
cube('Back wall',(0,5.5,4.5),(20,.15,9),wall)
cube('Left wall',(-5,0,4.5),(.15,20,9),wall)
for z,h in [(.14,.23),(.34,.055)]:
 cube('Left white baseboard',(-4.9,0,z),(.06,20,h),white)
 cube('Rear white baseboard',(0,5.39,z),(20,.06,h),white)
# Narrow desks in three regular ranks
for row,y in enumerate([-2.0,.35,2.7]):
 for col,x in enumerate([-2.65,.35,3.35]):
  cube('Desk %d %d top'%(row,col),(x,y,1.56),(2.94,.99,.065),top,.012)
  for dx in [-1.36,1.36]:
   for dy in [-.40,.40]:
    cyl('Slender pale desk leg',(x+dx,y+dy,.04),(x+dx,y+dy,1.53),.031,white)
# chair shell uses gently curved seat and back, one continuous moulded surface
def chair(x,y,ang=0):
 def pt(a,b,c):return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),c)
 # profile from front lip toward rear and up back
 profile=[(.43,.94),(.30,.91),(.0,.90),(-.27,.94),(-.40,1.05),(-.44,1.27),(-.49,1.53),(-.55,1.76),(-.59,1.84)]
 verts=[]; faces=[]; N=16
 for j,(yy,zz) in enumerate(profile):
  width=.46 if j<5 else .44-(j-5)*.018
  for i in range(N+1):
   u=2*i/N-1; verts.append(pt(u*width,yy+.055*u*u,zz+.055*u*u))
 for j in range(len(profile)-1):
  for i in range(N):
   a=j*(N+1)+i;faces.append((a,a+1,a+N+2,a+N+1))
 me=bpy.data.meshes.new('Curved shell mesh');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('Moulded armless swivel chair',me);s.collection.objects.link(o);o.data.materials.append(plastic)
 mod=o.modifiers.new('Smooth rounded shell','SUBSURF');mod.levels=2;mod.render_levels=2
 mod=o.modifiers.new('Shell thickness','SOLIDIFY');mod.thickness=.027
 for p in me.polygons:p.use_smooth=True
 cyl('Chrome central gas lift',pt(0,0,.22),pt(0,0,.88),.045,chrome)
 for i in range(5):
  a=i*math.tau/5+.2; dx=.47*math.cos(a);dy=.47*math.sin(a)
  cyl('Five star chrome spoke',pt(0,0,.27),pt(dx,dy,.18),.031,chrome)
  cyl('Caster fork',pt(dx,dy,.13),pt(dx,dy,.22),.025,chrome)
  # axle horizontal
  cyl('Caster wheel',pt(dx-.045,dy,.105),pt(dx+.045,dy,.105),.075,rubber)
for y in [.35,2.7]:
 for x in [-2.65,.35,3.35]:chair(x,y+.61,math.pi)
for x in [-3.45,-.25,4.1]:chair(x,-3.05,0)
# cabinets against side rear walls
for x,y in [(-4.35,1.55),(4.95,3.55)]:
 cube('White storage cabinet',(x,y,.91),(1.02,.49,1.82),white,.018)
 for dx in [-.25,.25]:
  cube('Inset cabinet door',(x+dx,y-.257,.92),(.466,.025,1.7),white,.008)
  cube('Door raised panel',(x+dx,y-.278,.92),(.395,.018,1.58),white,.006)
for x,y in [(-4.05,2.2),(5.55,3.45)]:
 cyl('Lamp circular foot',(x,y,.025),(x,y,.065),.24,chrome)
 cyl('Lamp slim upright',(x,y,.06),(x,y,2.45),.022,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.31,radius2=.20,depth=.48,location=(x,y,2.45));bpy.context.object.name='Tapered linen floor lamp shade';bpy.context.object.data.materials.append(shade)
 # visible warm shade with soft bulb
 bpy.ops.object.light_add(type='POINT',location=(x,y,2.28));bpy.context.object.data.energy=12;bpy.context.object.data.color=(1,.84,.65);bpy.context.object.data.shadow_soft_size=.2
# large soft room illumination
for loc,power,size in [((0,-3,6),1500,7),((-3,1,5),550,4)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=size
 o.rotation_euler=(Vector((0,1,0))-o.location).to_track_quat('-Z','Y').to_euler()
s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.63,.59,.55,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.35
# Bounded layout revision: bring the left edge and foreground silhouettes into frame.
for o in list(s.objects):
 if o.type=='MESH':
  if o.name.startswith(('Desk','Slender','Moulded','Chrome central','Five star','Caster')):
   x=o.location.x
   # Shell mesh coordinates are world-space; translate using its vertex centroid.
   if o.name.startswith('Moulded'):
    x=sum(v.co.x for v in o.data.vertices)/len(o.data.vertices)
   o.location.x += max(0,min(1.15,(3.35-x)*.19))
   o.location.y -= .35
  elif o.name.startswith(('Left wall','Left white')):
   o.location.x += .8
  elif o.name.startswith(('White storage','Inset cabinet','Door raised')) and o.location.x<0:
   o.location.x += .8
s.cycles.samples=48;s.cycles.use_denoising=True
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
