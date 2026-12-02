import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(4)
def mat(name, color, rough=.5, metallic=0):
 m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*color,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metallic
 return m
wall=mat('warm blush plaster',(.57,.43,.40),.9); floor=mat('dark glossy floor',(.095,.068,.059),.13); trim=mat('white skirting',(.77,.77,.75),.42); top=mat('charcoal desktop',(.035,.032,.03),.5); band=mat('pale tabletop inset',(.65,.63,.59),.5); steel=mat('brushed silver metal',(.43,.45,.45),.3,.75); black=mat('black chair shell',(.075,.075,.073),.43); seatmat=mat('seat inner grey',(.31,.31,.30),.55); caster=mat('caster black rubber',(.038,.038,.038),.4); white=mat('cabinet warm white',(.8,.8,.77),.5); shade=mat('lamp shade linen',(.42,.38,.32),.85)
def cube(n,loc,dim,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel:
  mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,verts=16):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
# room
cube('floor',(0,0,-.07),(18,20,.12),floor)
cube('back wall',(0,5.0,2.5),(18,.12,5),wall)
cube('left wall',(-5.2,0,2.5),(.12,18,5),wall)
cube('right wall',(5.8,0,2.5),(.12,18,5),wall)
cube('left baseboard',(-5.12,0,.11),(.08,10,.20),trim)
cube('back baseboard',(0,4.92,.11),(11,.08,.20),trim)
cube('right baseboard',(5.72,0,.11),(.08,10,.20),trim)
# desktops: broad rectangular tables across the room
for row,y in enumerate([3.45,1.95,.42,-1.25]):
 for j,x in enumerate([-3.25,-.1,3.05]):
  w=3.05; depth=.72 if row<3 else .90
  cube('tabletop %s %s'%(row,j),(x,y,.77),(w,depth,.055),top,.012)
  for dx in [-w/2+.13,w/2-.13]:
   for dy in [-depth/2+.10,depth/2-.10]:
    cyl('slender table leg',(x+dx,y+dy,.02),(x+dx,y+dy,.75),.025,steel)
# pale broad insert on nearest right table
cube('light stripe on near desk',(3.05,-1.31,.803),(3.00,.43,.008),band)
# chair shell via smooth parametric surface; faces seat and curved rising back
def chair(x,y,angle):
 ca,sa=math.cos(angle),math.sin(angle)
 def tr(p):
  a,b,c=p; return (x+ca*a-sa*b,y+sa*a+ca*b,c)
 # forward direction +Y; seat mesh rounded outline
 verts=[(-.36,-.24,.48),(-.31,.27,.48),(0,.34,.46),(.31,.27,.48),(.36,-.24,.48),(0,-.31,.48)]
 mesh=bpy.data.meshes.new('seat mesh'); mesh.from_pydata([tr(v) for v in verts],[],[(0,1,2,3,4,5)]); mesh.update(); ob=bpy.data.objects.new('moulded seat',mesh); s.collection.objects.link(ob); ob.data.materials.append(seatmat)
 so=ob.modifiers.new('seat thickness','SOLIDIFY'); so.thickness=.035; be=ob.modifiers.new('rounded seat','BEVEL'); be.width=.10; be.segments=4; ob.modifiers.new('seat normals','WEIGHTED_NORMAL')
 # gently bowed back rises from rear of seat
 vs=[]
 for z,w,yy in [(0.48,.32,-.25),(.62,.37,-.29),(.91,.36,-.36),(1.06,.27,-.39)]:
  for k in range(9):
   u=-1+2*k/8; vs.append(tr((u*w,yy+.07*u*u,z-.035*u*u)))
 fs=[]
 for a in range(3):
  for k in range(8):
   i=a*9+k; fs.append((i,i+1,i+10,i+9))
 mesh=bpy.data.meshes.new('curved back mesh'); mesh.from_pydata(vs,[],fs); mesh.update(); ob=bpy.data.objects.new('curved chair back',mesh); s.collection.objects.link(ob); ob.data.materials.append(black)
 for p in mesh.polygons:p.use_smooth=True
 sub=ob.modifiers.new('smooth shell','SUBSURF'); sub.levels=2; sol=ob.modifiers.new('shell thickness','SOLIDIFY'); sol.thickness=.035
 cyl('central chair post',tr((0,0,.12)),tr((0,0,.48)),.035,steel)
 for i in range(5):
  a=i*math.tau/5; ex=.40*math.cos(a); ey=.40*math.sin(a)
  cyl('star base spoke',tr((0,0,.15)),tr((ex,ey,.10)),.035,steel)
  cyl('caster stem',tr((ex,ey,.04)),tr((ex,ey,.12)),.018,steel)
  loc=tr((ex,ey,.045)); bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,location=loc); o=bpy.context.object; o.name='caster'; o.scale=(.065,.038,.045); o.data.materials.append(caster)
for x,y,a in [(-3.1,2.95,0),(-.1,2.95,0),(3.0,2.95,0),(-3.1,1.38,0),(-.1,1.38,0),(3.0,1.38,0),(-3.35,-1.1,-.7),(-.3,-1.55,-.45),(3.4,-2.05,-.25)]: chair(x,y,a)
# tall white storage cabinets
for x in [-4.75,5.25]:
 cube('white cabinet',(x,3.8,.76),(.72,.55,1.52),white,.02)
 cube('cabinet door seam',(x,3.515,.76),(.008,.008,1.38),trim)
# floor lamps, thin posts and tapered shades
for x in [-4.15,5.45]:
 y=3.7; cyl('lamp stem',(x,y,.02),(x,y,1.70),.018,steel)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.26,radius2=.15,depth=.42,location=(x,y,1.72)); bpy.context.object.name='linen lampshade'; bpy.context.object.data.materials.append(shade)
# soft broad illumination
world=bpy.data.worlds.new('soft room ambient') if not bpy.data.worlds else bpy.data.worlds[0]; s.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs['Color'].default_value=(.7,.65,.62,1); world.node_tree.nodes['Background'].inputs['Strength'].default_value=.35
for loc,power,size in [((0,-1,4.6),700,5),((-3,3,4.3),400,4),((4,3,4.3),350,4)]:
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape='DISK'; o.data.size=size
s.render.filepath='/app/final.png'; bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend'); bpy.ops.render.render(write_still=True)
