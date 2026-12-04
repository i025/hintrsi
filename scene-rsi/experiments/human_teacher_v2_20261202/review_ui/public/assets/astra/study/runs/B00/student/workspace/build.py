import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
s.render.threads_mode='FIXED'; s.render.threads=8

def mat(n,c,metal=0,rough=.5):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough; return m
wall=mat('Warm blush plaster',(.57,.46,.40),0,.85)
white=mat('Ivory painted metal',(.78,.79,.76),.12,.3)
top=mat('Charcoal desktop',(.075,.073,.070),0,.62)
plastic=mat('Graphite chair shell',(.105,.103,.095),0,.42)
chrome=mat('Polished aluminum',(.55,.59,.60),.85,.19)
rubber=mat('Caster rubber',(.045,.048,.045),0,.45)
floor=mat('Dark polished tile',(.065,.048,.042),.25,.09)
shade=mat('Linen shades',(.52,.48,.40),0,.85)
def cube(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
cube('Floor',(0,0,-.07),(24,26,.14),floor)
cube('Back wall',(0,5.3,4.5),(20,.16,9),wall)
cube('Left wall',(-4.9,-2,4.5),(.16,15,9),wall)
cube('Back skirting',(0,5.18,.15),(20,.07,.3),white)
cube('Left skirting',(-4.79,-2,.15),(.07,15,.3),white)
# Fine tile seams
seam=mat('Tile joints',(.09,.074,.065),0,.3)
for x in range(-10,11,2): cube('Tile seam',(x,0,.001),(.007,24,.002),seam)
for y in range(-12,13,2): cube('Tile seam',(0,y,.001),(22,.007,.002),seam)
def desk(x,y):
 cube('Thin rectangular desk top',(x,y,1.5),(2.72,.95,.065),top,.008)
 for dx in [-1.22,1.22]:
  for dy in [-.35,.35]:
   rod('White tubular desk leg',(x+dx,y+dy,.04),(x+dx,y+dy,1.47),.028,white)
   rod('Foot cap',(x+dx,y+dy,.015),(x+dx,y+dy,.07),.031,rubber)
 for dy in [-.35,.35]: cube('Under top rail',(x,y+dy,1.42),(2.5,.035,.065),white)
# one continuous curved molded seat and back, with rounded outline
# local y positive is back

def chair(x,y,ang=0):
 def world(p):
  a,b,z=p; return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 verts=[]; faces=[]
 profile=[(-.40,.88,.40),(-.32,.85,.45),(-.08,.84,.46),(.18,.87,.44),(.30,.98,.43),(.34,1.18,.42),(.39,1.44,.39),(.40,1.58,.34)]
 for yy,z,w in profile:
  for i in range(13):
   t=-1+2*i/12; verts.append(world((t*w,yy,z+.045*t*t)))
 for j in range(len(profile)-1):
  for i in range(12):
   a=j*13+i; faces.append((a,a+1,a+14,a+13))
 mesh=bpy.data.meshes.new('Molded shell mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('Curved armless chair shell',mesh); s.collection.objects.link(o); o.data.materials.append(plastic)
 for p in mesh.polygons:p.use_smooth=True
 sub=o.modifiers.new('Smooth shell','SUBSURF'); sub.levels=2
 sol=o.modifiers.new('Shell thickness','SOLIDIFY'); sol.thickness=.035
 bev=o.modifiers.new('Rounded rim','BEVEL'); bev.width=.015; bev.segments=3
 rod('Chair gas lift',world((0,0,.22)),world((0,0,.83)),.045,chrome)
 cube('Seat mounting plate',world((0,0,.81)),(.28,.25,.05),rubber,.02)
 for i in range(5):
  a=i*2*math.pi/5; xx=.43*math.cos(a); yy=.43*math.sin(a)
  rod('Five star base spoke',world((0,0,.26)),world((xx,yy,.16)),.035,chrome)
  rod('Caster pin',world((xx,yy,.10)),world((xx,yy,.18)),.023,chrome)
  p=world((xx,yy,.085)); wheel=rod('Caster wheel',(p[0]-.045,p[1],p[2]),(p[0]+.045,p[1],p[2]),.075,rubber)
for y in [-1.9,.35,2.6]:
 for x in [-3.0,-.2,2.6]:
  desk(x,y)
  chair(x,y-.80,math.pi if x>-2 else 2.25)
# tall shallow white cabinets flanking desks
for x in [-4.25,4.22]:
 y=2.55
 cube('White storage cabinet',(x,y,.99),(.82,.43,1.98),white,.015)
 for dx in [-.205,.205]:
  cube('Inset cabinet door',(x+dx,y-.235,1.0),(.385,.028,1.86),white,.007)
  cube('Door raised border',(x+dx,y-.254,1.87),(.32,.025,.025),white)
  cube('Small door handle',(x+dx+(-.12 if dx>0 else .12),y-.28,.99),(.025,.04,.10),white,.009)
for x in [-3.8,4.85]:
 y=3.45
 rod('Lamp stem',(x,y,.08),(x,y,2.55),.025,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.25,depth=.045,location=(x,y,.04)); bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.28,radius2=.19,depth=.47,location=(x,y,2.55)); bpy.context.object.name='Tapered linen floor lamp shade'; bpy.context.object.data.materials.append(shade)
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.name=n; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft window',(-3,-5,6),1200,5,(0,1,0))
area('Ceiling fill',(3,1,6),700,5,(0,1,0))
s.world.color=(.24,.24,.24)
# Reorient the editable room assembly, leaving the initialized camera untouched.
from mathutils import Matrix
rotation=Matrix.Rotation(-.18,4,'Z')
for obj in list(s.objects):
 if obj.type=='MESH':
  obj.matrix_world=rotation @ obj.matrix_world
  obj.location.x+=1.25
  obj.location.y-=.65
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
