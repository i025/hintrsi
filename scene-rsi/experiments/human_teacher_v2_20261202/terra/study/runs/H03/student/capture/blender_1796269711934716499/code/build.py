import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
sc=bpy.context.scene
# materials
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm blush plaster',(0.66,.54,.51),.9); floor=mat('dark polished floor',(.018,.012,.010),.09); white=mat('painted white trim',(.81,.80,.77),.45); desk=mat('charcoal desk tops',(.032,.030,.029),.62); chairmat=mat('graphite molded shell',(.13,.13,.13),.38); steel=mat('satin metal',(.47,.48,.47),.24,.72); black=mat('caster rubber',(.035,.035,.035),.48); shade=mat('linen lampshade',(.47,.42,.36),.85)
def cube(n,loc,dim,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,verts=16):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
cube('floor',(0,0,-.09),(20,20,.18),floor)
cube('rear wall',(0,5.4,2.7),(16,.15,5.4),wall)
cube('left wall',(-5.4,0,2.7),(.15,11,5.4),wall)
cube('rear baseboard',(0,5.28,.13),(10.8,.08,.26),white,.015); cube('rear molding',(0,5.23,.26),(10.8,.09,.035),white,.01)
cube('left baseboard',(-5.28,0,.13),(.08,10.6,.26),white,.015); cube('left molding',(-5.23,0,.26),(.09,10.6,.035),white,.01)
# rectangular desks in rows
def table(x,y,w,d):
 cube('table top',(x,y,.76),(w,d,.045),desk,.008)
 for xx in [x-w/2+.09,x+w/2-.09]:
  for yy in [y-d/2+.09,y+d/2-.09]: cyl('table leg',(xx,yy,.035),(xx,yy,.74),.022,steel,12)
# aligned side by side, depth rows
for y in [3.55,1.65,-.45]:
 for x,w in [(-2.65,2.05),(-.55,2.05),(1.55,2.05),(3.65,2.05)]: table(x,y,w,.72)
# shells formed as continuous curved surface; front faces toward camera (-Y)
def chair(x,y,angle=0):
 def tr(p):
  xx,yy,zz=p; return (x+xx*math.cos(angle)-yy*math.sin(angle),y+xx*math.sin(angle)+yy*math.cos(angle),zz)
 # smooth curving bucket seat and back, grid
 verts=[]; faces=[]
 sections=[(-.32,.48,.25),(-.12,.46,.30),(.10,.48,.32),(.22,.56,.31),(.27,.72,.31),(.29,.99,.29),(.28,1.10,.26)]
 for yy,z,half in sections:
  for i in range(9):
   t=(i-4)/4; verts.append(tr((half*t, yy+.055*t*t,z+.07*t*t)))
 for j in range(len(sections)-1):
  for i in range(8):
   a=j*9+i; faces.append((a,a+1,a+10,a+9))
 mesh=bpy.data.meshes.new('molded seat mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('curved chair shell',mesh); sc.collection.objects.link(o); o.data.materials.append(chairmat)
 for p in mesh.polygons:p.use_smooth=True
 mod=o.modifiers.new('shell thickness','SOLIDIFY'); mod.thickness=.025
 mod=o.modifiers.new('rounded shell','SUBSURF'); mod.levels=2
 cyl('chair stem',tr((0,0,.12)),tr((0,0,.47)),.035,steel)
 for k in range(5):
  a=2*math.pi*k/5; end=(.38*math.cos(a),.38*math.sin(a),.09); cyl('chair spoke',tr((0,0,.14)),tr(end),.025,steel,12); cyl('caster fork',tr(end),tr((end[0],end[1],.055)),.023,steel,10)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,location=tr((end[0],end[1],.045))); q=bpy.context.object; q.name='caster wheel'; q.scale=(.055,.035,.045); q.data.materials.append(black)
for x,y,a in [(-3.1,2.9,0),(-.85,2.9,0),(1.4,2.9,0),(3.6,2.9,0),(-2.7,1.25,0),(-.4,1.25,0),(2,1.25,0),(4.1,1.25,0),(-3.4,-1.25,-.7),(-.9,-1.55,0),(2.1,-1.55,0),(4.4,-1.55,0)]: chair(x,y,a)
# storage cabinets
def cabinet(x,y):
 cube('white storage cabinet',(x,y,.58),(.8,.38,1.16),white,.01)
 for dx in [-.195,.195]:
  cube('cabinet door',(x+dx,y-.198,.61),(.37,.015,1.06),white,.006)
  cube('door handle',(x+dx+(.13 if dx<0 else -.13),y-.211,.93),(.015,.015,.14),steel,.004)
cabinet(-4.8,4.3); cabinet(4.8,4.3)
def lamp(x,y):
 cyl('lamp stem',(x,y,.03),(x,y,1.65),.017,steel)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.23,radius2=.14,depth=.4,location=(x,y,1.8)); bpy.context.object.name='tapered lampshade'; bpy.context.object.data.materials.append(shade)
lamp(-4.55,4.2); lamp(5,4)
# illumination
world=sc.world
world.use_nodes=True; world.node_tree.nodes['Background'].inputs['Color'].default_value=(.65,.60,.57,1); world.node_tree.nodes['Background'].inputs['Strength'].default_value=.35
def area(loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area((0,-1,5.5),900,7,(0,2,0)); area((-4,1,4),350,5,(0,2,1)); area((4,3,4),300,4,(0,2,0))
sc.render.filepath='/app/final.png'; bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend'); bpy.ops.render.render(write_still=True)
