import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(4)
def mat(n,c,rough=.6,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm blush plaster',(.64,.49,.46)); floor=mat('dark reflective polished floor',(.045,.027,.022),.1,.3); white=mat('warm white trim',(.78,.77,.74)); desk=mat('charcoal laminate',(.095,.09,.087),.48); edge=mat('desk dark edge',(.045,.043,.041)); chrome=mat('brushed chrome',(.48,.48,.46),.24,.75); black=mat('black plastic',(.055,.055,.052),.5); seat=mat('dark grey molded chair',(.14,.14,.135),.46); shade=mat('linen beige shade',(.48,.42,.36),.8)
def cube(n,loc,scale,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bev; mod.segments=3; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,vertices=16):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
# room
cube('floor',(0,1,-.08),(15,17,.16),floor)
cube('back wall',(0,5.2,2.5),(14,.15,5),wall)
cube('left wall',(-5.8,0,2.5),(.15,10.5,5),wall)
cube('back baseboard',(0,5.09,.13),(14,.07,.25),white,.012)
cube('left baseboard',(-5.7,0,.13),(.07,10.4,.25),white,.012)
# cabinets
for x in [-4.45,4.7]:
 cube('white storage cabinet',(x,4.5,.65),(.75,.48,1.3),white,.012)
 for dx in [-.19,.19]:
  cube('cabinet door',(x+dx,4.248,.67),(.35,.025,1.19),white,.006)
  cube('door inset',(x+dx,4.23,1.19),(.25,.008,.012),chrome)
# lamps
for x in [-4.03,5.35]:
 cyl('lamp pole',(x,4.55,.05),(x,4.55,1.95),.022,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.22,radius2=.14,depth=.38,location=(x,4.55,2.08)); bpy.context.object.name='tapered lampshade'; bpy.context.object.data.materials.append(shade)
# desks in rows, long narrow separate table tops
for y in [3.1,1.65,.15]:
 for x in [-3.0,-.85,1.3,3.45]:
  cube('individual charcoal desktop',(x,y,.77),(2.08,.73,.055),desk,.008)
  for xx in [x-.94,x+.94]:
   for yy in [y-.27,y+.27]: cyl('slender table leg',(xx,yy,.02),(xx,yy,.74),.018,chrome,12)
# chairs facing back of room; shell as curved mesh

def chair(x,y,rot=0):
 # shell seat gently curved and back rising behind toward camera (negative y)
 def tr(p):
  px,py,pz=p; return (x+px*math.cos(rot)-py*math.sin(rot),y+px*math.sin(rot)+py*math.cos(rot),pz)
 # seat mesh using grid with bowl depression
 verts=[]; faces=[]
 for j in range(6):
  yy=-.30+j*.12
  for i in range(9):
   xx=-.36+i*.09; z=.51+.09*(abs(xx)/.36)**2+.025*(abs(yy)/.3)**2
   verts.append(tr((xx,yy,z)))
 for j in range(5):
  for i in range(8): a=j*9+i; faces.append((a,a+1,a+10,a+9))
 # back behind seat
 off=len(verts)
 for j in range(8):
  t=j/7; z=.52+t*.64; yy=-.27-.13*t
  width=.36*(1-.17*t)
  for i in range(9):
   u=(i-4)/4; verts.append(tr((u*width,yy+.08*u*u,z-.035*u*u)))
 for j in range(7):
  for i in range(8): a=off+j*9+i; faces.append((a,a+9,a+10,a+1))
 me=bpy.data.meshes.new('curved chair shell mesh'); me.from_pydata(verts,[],faces); me.update(); ob=bpy.data.objects.new('molded chair seat and back',me); s.collection.objects.link(ob); ob.data.materials.append(seat)
 for p in me.polygons:p.use_smooth=True
 so=ob.modifiers.new('shell thickness','SOLIDIFY'); so.thickness=.025
 su=ob.modifiers.new('smooth shell','SUBSURF'); su.levels=2
 cyl('chair central post',tr((0,0,.12)),tr((0,0,.51)),.035,chrome)
 for k in range(5):
  a=k*math.tau/5; dx=.34*math.cos(a); dy=.34*math.sin(a)
  cyl('chair five star base',tr((0,0,.13)),tr((dx,dy,.08)),.027,chrome)
  cyl('caster stem',tr((dx,dy,.08)),tr((dx,dy,.045)),.025,black)
  cyl('caster wheel',tr((dx-.035,dy,.035)),tr((dx+.035,dy,.035)),.042,black)
for y in [2.55,1.08,-.42]:
 for x in [-3.3,-1.15,1.0,3.15]: chair(x,y,random.uniform(-.17,.17))
# foreground chairs
chair(-3.8,-1.9,-.25); chair(-.8,-2.05,.05); chair(3.4,-2.0,-.1)
# Bring the furnishings and rear wall closer to the fixed camera.
for ob in list(s.objects):
 if ob.type == 'MESH' and ob.name != 'floor' and not ob.name.startswith('left wall') and not ob.name.startswith('left baseboard'):
  ob.location.y -= 1.4
 if ob.name.startswith('left wall') or ob.name.startswith('left baseboard'):
  ob.location.x += 0.8
# illumination
world=s.world or bpy.data.worlds.new('World'); s.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs['Color'].default_value=(1,.86,.8,1); world.node_tree.nodes['Background'].inputs['Strength'].default_value=.45
def area(loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area((0,-1,5.8),950,7,(0,1,0)); area((-4,1,4),450,5,(0,2,1))
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
