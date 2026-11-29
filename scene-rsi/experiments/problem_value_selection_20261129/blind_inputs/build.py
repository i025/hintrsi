import bpy, math, random
from mathutils import Vector
random.seed(17)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
# materials
def mat(n,c,rough=.7,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
white=mat('warm off-white plaster',(.75,.75,.73)); trim=mat('painted white trim',(.92,.92,.89)); wood=mat('pale natural maple',(.69,.46,.31)); woodlight=mat('window frame pale wood',(.82,.62,.49)); blind=mat('peach timber blinds',(.78,.59,.47)); dark=mat('charcoal door',(.18,.18,.17)); black=mat('black metal',(.012,.014,.014),.35); chairmat=mat('light gray molded plastic',(.47,.49,.49),.48); tabletop=mat('dark gray tabletop',(.19,.20,.20)); potmat=mat('glazed teal ceramic',(.025,.24,.24),.28); soil=mat('dark potting soil',(.055,.045,.035)); leafm=[mat('grass olive '+str(i),c) for i,c in enumerate([(.13,.17,.055),(.22,.24,.07),(.31,.29,.09),(.09,.13,.035)])]
def cube(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bevel; mod.segments=2; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,vertices=12):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
def mesh(n,verts,faces,ma):
 me=bpy.data.meshes.new(n); me.from_pydata(verts,[],faces); me.update(); o=bpy.data.objects.new(n,me); bpy.context.collection.objects.link(o); o.data.materials.append(ma); return o
# room, floor plank geometry
floorbase=mat('floor joints',(.21,.20,.18)); cube('floor foundation',(-2.5,.0,-.11),(7,8,.2),floorbase)
planks=[mat('wood floor variation '+str(i),c) for i,c in enumerate([(.37,.34,.30),(.42,.39,.35),(.34,.32,.29),(.46,.42,.37),(.39,.37,.33)])]
for j in range(29):
 x=-6+j*.25
 for k in range(9):
  y=-4.5+k*1.05+(j%2)*.52
  cube('individual oak floor plank',(x,y,0),(.244,1.043,.025),random.choice(planks))
# back and side wall
cube('back wall',(-2.7,3.05,1.65),(5.4,.12,3.3),white)
# right wall with real door opening y 0.4 to 1.6
cube('right wall far',(0,2.34,1.65),(.12,1.32,3.3),white)
cube('right wall near',(0,-1.9,1.65),(.12,4.6,3.3),white)
cube('right wall over doorway',(0,1.0,2.83),(.12,1.36,.94),white)
cube('baseboard back',(-2.7,2.95,.09),(5.4,.08,.18),trim,.01)
for y,l in [(-1.9,4.6),(2.33,1.34)]: cube('baseboard right',(-.075,y,.09),(.09,l,.18),trim,.01)
# door dark slab with raised panel outlines on wall plane
cube('door leaf',(-.035,1.0,1.13),(.09,1.18,2.26),dark,.012)
for y in [.34,1.66]: cube('door white jamb',(-.085,y,1.17),(.08,.085,2.34),trim,.008)
cube('door head trim',(-.085,1,2.34),(.08,1.4,.09),trim,.008)
# outlines thin frame strips on face
edge=mat('door panel inset edge',(.105,.105,.10)); panel=mat('door panel center',(.205,.205,.195))
for y in [.71,1.29]:
 for z,h in [(.39,.54),(.94,.44),(1.48,.36),(1.96,.34)]:
  cube('recessed rectangular door panel',(-.087,y,z),(.014,.43,h),edge,.006)
  cube('inner panel',(-.097,y,z),(.009,.405,h-.025),panel,.004)
# window horizontal blinds on back wall
cube('window shade backing',(-3.27,2.975,2.20),(2.65,.04,1.23),blind)
for z in [1.54,2.86]: cube('window horizontal frame',(-3.27,2.89,z),(2.94,.13,.13),woodlight,.01)
for x in [-4.70,-1.84]: cube('window vertical frame',(x,2.89,2.20),(.13,.13,1.43),woodlight,.01)
for i in range(29):
 z=1.59+i*.044; cube('individual horizontal blind slat',(-3.27,2.925,z),(2.72,.05,.025),woodlight,.003)
# open cubby shelf on back wall
sx=-3.12; sy=2.64; w=2.68; h=1.12; dep=.42
cube('shelf top',(sx,sy,h),(w,dep,.10),wood,.008); cube('shelf bottom',(sx,sy,.08),(w,dep,.09),wood,.006)
for x in [sx-w/2+.045,sx+w/2-.045]: cube('bookcase side',(x,sy,.58),(.09,dep,1.04),wood,.005)
cube('shelf middle',(sx,sy,.56),(w,dep,.07),wood,.005)
for x in [sx-.8,sx-.27,sx+.27,sx+.8]: cube('vertical cubby divider',(x,sy,.58),(.055,dep,1.02),wood,.004)
# white narrow storage at end
cube('tall white cabinet',(-1.46,2.67,.58),(.55,.48,1.16),trim,.015)
cube('cabinet inset panel',(-1.46,2.41,.60),(.44,.012,.94),white,.005)
# floor lamp
cyl('lamp foot',(-4.97,2.38,.025),(-4.97,2.38,.055),.15,black,32); cyl('lamp stem',(-4.97,2.38,.05),(-4.97,2.38,1.65),.012,black)
bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=.27,radius2=.18,depth=.48,location=(-4.97,2.38,1.58)); bpy.context.object.name='ivory lampshade'; bpy.context.object.data.materials.append(trim)
# two desks foreground
for x,y in [(-4.20,-1.75),(-2.30,-2.6)]:
 cube('gray rectangular desktop',(x,y,.75),(1.85,1.30,.09),tabletop,.018)
 for dx in [-.78,.78]:
  for dy in [-.48,.48]: cube('desk leg',(x+dx,y+dy,.37),(.045,.045,.74),black)
# chair shell custom surface orientation: backs toward rear y+; seat extends toward y-
def chair(cx,cy,ang):
 def tr(x,y,z): return (cx+x*math.cos(ang)-y*math.sin(ang),cy+x*math.sin(ang)+y*math.cos(ang),z)
 # shell rows from front seat to high back, each with width and height and curve
 rows=[(-.43,.71,.33),(-.32,.67,.43),(0,.66,.47),(.28,.72,.43),(.38,.88,.39),(.42,1.15,.36),(.46,1.47,.30),(.43,1.55,.24)]
 verts=[]; steps=10
 for y,z,w in rows:
  for i in range(steps+1):
   t=i/steps*2-1; verts.append(tr(t*w,y,z+.11*t*t))
 faces=[]
 for j in range(len(rows)-1):
  for i in range(steps): a=j*(steps+1)+i; faces.append((a,a+1,a+steps+2,a+steps+1))
 o=mesh('sculpted one piece chair seat and back',verts,faces,chairmat); sol=o.modifiers.new('shell thickness','SOLIDIFY'); sol.thickness=.035; sub=o.modifiers.new('smooth molded curves','SUBSURF'); sub.levels=2
 for p in o.data.polygons:p.use_smooth=True
 cyl('chair central post',tr(0,0,.15),tr(0,0,.68),.035,black,20)
 for i in range(5):
  a=2*math.pi*i/5; x=.46*math.cos(a); y=.46*math.sin(a)
  cyl('chair star base spoke',tr(0,0,.16),tr(x,y,.09),.035,black)
  cyl('caster stem',tr(x,y,.09),tr(x,y,.055),.025,black)
  # wheels oriented along x
  cyl('black caster wheel',tr(x-.045,y,.055),tr(x+.045,y,.055),.07,black,16)
chair(-2.45,1.05,-.3); chair(-1.65,-.72,-.55)
# potted grass plant at foreground right
bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.39,radius2=.53,depth=.52,location=(-.65,-2.9,.27)); bpy.context.object.name='large teal planter'; bpy.context.object.data.materials.append(potmat)
cyl('dark soil',(-.65,-2.9,.52),(-.65,-2.9,.54),.50,soil,48)
# slender tapered grass blade triangular mesh, curving outward
for i in range(220):
 a=random.random()*2*math.pi; r=random.random()**.5*.38; x=-.65+math.cos(a)*r; y=-2.9+math.sin(a)*r; height=random.uniform(.48,1.4); spread=random.uniform(.12,.48); dx=math.cos(a)*spread; dy=math.sin(a)*spread; width=random.uniform(.008,.024); px=-math.sin(a)*width; py=math.cos(a)*width
 verts=[(x-px,y-py,.53),(x+px,y+py,.53),(x+dx*.45+px*.4,y+dy*.45+py*.4,.53+height*.62),(x+dx,y+dy,.53+height),(x+dx*.45-px*.4,y+dy*.45-py*.4,.53+height*.62)]
 mesh('individual pointed grass blade',verts,[(0,1,2,3,4)],random.choice(leafm))
# lighting and camera
world=bpy.context.scene.world or bpy.data.worlds.new('World'); bpy.context.scene.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs[0].default_value=(.8,.8,.8,1); world.node_tree.nodes['Background'].inputs[1].default_value=.7
bpy.ops.object.light_add(type='AREA', location=(-3,-2,5.8)); bpy.context.object.data.energy=750; bpy.context.object.data.shape='DISK'; bpy.context.object.data.size=5
bpy.ops.object.camera_add(location=(-6.8,-7.5,4.5)); cam=bpy.context.object; cam.rotation_euler=(Vector((-1.9,1.1,1.05))-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.lens=28; bpy.context.scene.camera=cam
scene=bpy.context.scene; scene.render.engine='CYCLES'; scene.cycles.samples=32; scene.cycles.use_denoising=True; scene.render.threads_mode='FIXED'; scene.render.threads=8; scene.render.resolution_x=640; scene.render.resolution_y=360; scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX'; scene.render.image_settings.file_format='PNG'; scene.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend'); bpy.ops.render.render(write_still=True)
