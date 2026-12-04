import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
S=bpy.context.scene
random.seed(3)
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm blush plaster',(.63,.51,.48),.85); floor=mat('dark glossy brown floor',(.035,.023,.020),.08); top=mat('charcoal laminate',(.095,.09,.085),.52); white=mat('white painted cabinet',(.78,.79,.77),.4); trim=mat('white baseboard',(.87,.86,.83),.4); steel=mat('brushed metal',(.52,.54,.53),.25,.65); black=mat('chair charcoal shell',(.095,.095,.09),.42); rubber=mat('casters',(.035,.035,.035),.5); shade=mat('taupe lampshade',(.46,.42,.37),.8)
def cube(n,loc,scale,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bev; mod.segments=3; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,verts=12):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
# room: rear y=5, left x=-5
cube('floor',(0,0,-.08),(16,19,.16),floor)
cube('back wall',(0,5.3,2.5),(16,.14,5),wall)
cube('left wall',(-4.1,0,2.5),(.14,18,5),wall)
cube('back skirting',(0,5.18,.13),(10,.08,.26),trim,.015)
cube('left skirting',(-4.01,0,.13),(.08,10.4,.26),trim,.015)
def table(x,y,w=2.45,d=.73):
 cube('thin rectangular desktop',(x,y,.76),(w,d,.055),top,.012)
 for dx in [-w/2+.12,w/2-.12]:
  for dy in [-d/2+.10,d/2-.10]: cyl('slender table leg',(x+dx,y+dy,.03),(x+dx,y+dy,.735),.024,steel)
 # dark apron
 cube('table underside',(x,y,.71),(w-.16,d-.14,.06),top)
def chair(x,y,ang=0):
 # chair front faces camera, back further +y
 def P(a,b,z): return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 # dished seat as rounded box, curved back made via mesh
 seat=cube('molded seat',P(0,0,.49),(.55,.53,.085),black,.12); seat.rotation_euler[2]=ang
 verts=[]; faces=[]
 # curved back, arch edges and slightly reclining
 for j in range(7):
  z=.49+j*.075; width=.29*(1-.10*j/6)
  for i in range(9):
   u=(i-4)/4; a=width*u; b=.21+.06*(1-u*u)+.11*j/6; zz=z-.035*u*u
   verts.append(P(a,b,zz))
 for j in range(6):
  for i in range(8):
   k=j*9+i; faces.append((k,k+1,k+10,k+9))
 mesh=bpy.data.meshes.new('curved shell mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('curved chair back',mesh); S.collection.objects.link(o); o.data.materials.append(black); sol=o.modifiers.new('shell thickness','SOLIDIFY'); sol.thickness=.025; sub=o.modifiers.new('smooth','SUBSURF'); sub.levels=2
 for p in mesh.polygons: p.use_smooth=True
 cyl('chair gas lift',P(0,0,.16),P(0,0,.48),.032,steel)
 for i in range(5):
  a=2*math.pi*i/5; dx=.32*math.cos(a); dy=.32*math.sin(a); cyl('five star foot',P(0,0,.14),P(dx,dy,.09),.023,steel); cyl('caster stem',P(dx,dy,.1),P(dx,dy,.055),.015,steel)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=1,location=P(dx,dy,.045)); ob=bpy.context.object; ob.name='black caster wheel'; ob.scale=(.055,.035,.045); ob.data.materials.append(rubber)
# desks three rows
for yy in [3.0,1.45]:
 for xx in [-2.9,-.25,2.4]: table(xx,yy,2.5,.72)
# foreground row
for xx in [-2.9,-.25,2.4]: table(xx,-.5,2.5,.8)
for yy in [3.3,1.75,-.2]:
 for xx in [-2.9,-.25,2.4]: chair(xx,yy,.02)
# cabinets flanking back wall
for x in [-3.65,4.3]:
 cube('white storage cupboard',(x,4.65,.67),(.72,.52,1.34),white,.025)
 for dx in [-.18,.18]:
  cube('cabinet door',(x+dx,4.377,.7),(.335,.025,1.23),trim,.008)
  cube('cabinet recessed handle',(x+dx+(.12 if dx<0 else -.12),4.355,1.12),(.018,.015,.1),steel,.005)
def lamp(x,y):
 cyl('lamp foot',(x,y,.035),(x,y,.06),.22,steel,32); cyl('lamp stem',(x,y,.06),(x,y,1.78),.018,steel)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.26,radius2=.16,depth=.40,location=(x,y,1.8)); bpy.context.object.name='tapered linen shade'; bpy.context.object.data.materials.append(shade)
lamp(-3.65,4.1); lamp(4.7,4.1)
# Shift the classroom furnishings closer to the fixed viewpoint.
for ob in list(S.objects):
 if ob.type == 'MESH' and ob.name not in {'floor','back wall','left wall','back skirting','left skirting'}:
  ob.location.y -= 1.15
# broad soft illumination
world=S.world; world.color=(.35,.35,.35)
def area(loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area((0,-1,5),800,6,(0,2,0)); area((-3,2,4),450,4,(0,2,1)); area((4,3,4),350,4,(0,2,1))
S.render.resolution_x=640; S.render.resolution_y=360; S.render.resolution_percentage=100
S.cycles.samples=32
S.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
