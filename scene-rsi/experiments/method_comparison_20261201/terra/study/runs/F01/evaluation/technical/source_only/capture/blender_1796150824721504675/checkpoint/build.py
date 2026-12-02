import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(8)
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm blush plaster',(0.68,.54,.51),.85); floor=mat('polished dark brown floor',(.075,.050,.044),.16); white=mat('warm white cabinetry',(.81,.80,.77),.5); trim=mat('white skirting',(.85,.84,.80),.55); desk=mat('charcoal tabletop',(.105,.10,.095),.5); chrome=mat('brushed steel',(.48,.49,.48),.24,.8); chairmat=mat('dark grey chair shell',(.115,.12,.12),.37); wheel=mat('black rubber',(.045,.048,.05),.45); shade=mat('linen lampshade',(.55,.50,.43),.8)
def cube(n,loc,dim,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev:
  mod=o.modifiers.new('subtle softened edges','BEVEL'); mod.width=bev; mod.segments=2; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma,verts=12):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
# room
cube('floor',(0,0,-.10),(20,20,.2),floor)
cube('back wall',(0,4.7,2.6),(18,.15,5.2),wall)
cube('left wall',(-5.2,0,2.6),(.15,12,5.2),wall)
cube('back white baseboard',(0,4.59,.15),(18,.07,.23),trim,.012)
cube('left white baseboard',(-5.1,0,.15),(.07,12,.23),trim,.012)
cube('back upper baseboard',(0,4.55,.29),(18,.08,.045),trim,.01)
cube('left upper baseboard',(-5.06,0,.29),(.08,12,.045),trim,.01)
# tables individual panels in rows
for row,y in enumerate([-1.6,.35,2.18]):
 for col,x in enumerate([-3.05,-.6,1.85,4.3]):
  w=2.35; depth=.83
  cube('desk top %d %d'%(row,col),(x,y,.77),(w,depth,.055),desk,.012)
  for dx in [-w/2+.12,w/2-.12]:
   for dy in [-depth/2+.09,depth/2-.09]: rod('desk tubular leg',(x+dx,y+dy,.03),(x+dx,y+dy,.74),.022,chrome)
# shell via a curved mesh: back extends above contoured seat

def chair(x,y,angle=0):
 # chair faces positive y, back toward camera
 ca,sa=math.cos(angle),math.sin(angle)
 def P(v):
  a,b,c=v; return (x+a*ca-b*sa,y+a*sa+b*ca,c)
 # seat contoured surface, front is positive y
 verts=[]; faces=[]
 for j in range(7):
  yy=-.30+j*.10
  for i in range(9):
   xx=-.34+i*.085; z=.47+.07*(abs(xx)/.34)**2+.025*(abs(yy)/.3)**2
   verts.append(P((xx,yy,z)))
 for j in range(6):
  for i in range(8):
   k=j*9+i; faces.append((k,k+1,k+10,k+9))
 mesh=bpy.data.meshes.new('seat mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('molded seat',mesh); bpy.context.collection.objects.link(o); o.data.materials.append(chairmat); sol=o.modifiers.new('shell thickness','SOLIDIFY'); sol.thickness=.025; sub=o.modifiers.new('smooth seat','SUBSURF'); sub.levels=2
 for p in mesh.polygons:p.use_smooth=True
 # rounded trapezoidal back curved
 verts=[]; faces=[]
 for j in range(8):
  z=.48+j*.10; width=.32*(1-.16*(j/7)**2)
  for i in range(9):
   u=-1+i*.25; xx=u*width; yy=-.30-.13*j/7+.09*u*u
   verts.append(P((xx,yy,z)))
 for j in range(7):
  for i in range(8):
   k=j*9+i; faces.append((k,k+1,k+10,k+9))
 me=bpy.data.meshes.new('back mesh'); me.from_pydata(verts,[],faces); me.update(); ob=bpy.data.objects.new('curved molded chair back',me); bpy.context.collection.objects.link(ob); ob.data.materials.append(chairmat); mod=ob.modifiers.new('shell thickness','SOLIDIFY'); mod.thickness=.035; mod=ob.modifiers.new('rounded back','SUBSURF'); mod.levels=2
 for p in me.polygons:p.use_smooth=True
 rod('chair central pedestal',P((0,0,.13)),P((0,0,.48)),.035,chrome)
 for k in range(5):
  a=2*math.pi*k/5; ex=.39*math.cos(a); ey=.39*math.sin(a)
  rod('chair five star base',P((0,0,.14)),P((ex,ey,.075)),.027,chrome)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=6,radius=.065,location=P((ex,ey,.055))); bpy.context.object.name='caster wheel'; bpy.context.object.scale=(1,.65,1); bpy.context.object.data.materials.append(wheel)
for x,y,a in [(-3.1,-2.45,-.12),(-.55,-2.5,.08),(2.15,-2.55,-.12),(-2.7,-.55,.04),(-.2,-.5,.05),(2.25,-.55,-.04),(-2.6,1.30,0),(-.2,1.32,0),(2.2,1.3,0)]: chair(x,y,a)
# cabinets on back side
for x in [-4.25,4.05]:
 cube('white storage cabinet',(x,3.97,.73),(.8,.48,1.46),white,.018)
 for dx in [-.20,.20]:
  cube('cabinet door',(x+dx,3.715,.75),(.38,.025,1.35),trim,.006)
  cube('cabinet handle',(x+dx+(.13 if dx<0 else -.13),3.69,1.03),(.018,.025,.16),chrome,.006)
# lamps
for x in [-3.8,4.65]:
 y=3.9
 rod('floor lamp stem',(x,y,.03),(x,y,1.85),.018,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.23,radius2=.14,depth=.43,location=(x,y,1.96)); bpy.context.object.name='tapered linen lamp shade'; bpy.context.object.data.materials.append(shade)
# Bring the furniture and back wall closer to the fixed camera.
for ob in list(bpy.context.scene.objects):
 if ob.type == 'MESH' and ob.name not in {'floor', 'back wall', 'left wall', 'back white baseboard', 'left white baseboard', 'back upper baseboard', 'left upper baseboard'}:
  ob.location.y -= .8
for name in ['back wall','back white baseboard','back upper baseboard']:
 bpy.data.objects[name].location.y -= .8
for name in ['left wall','left white baseboard','left upper baseboard']:
 bpy.data.objects[name].location.x += 1.1
floor.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.035,.021,.018,1)
# illumination
world=s.world or bpy.data.worlds.new('World'); s.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs[0].default_value=(.72,.68,.65,1); world.node_tree.nodes['Background'].inputs[1].default_value=.65
bpy.ops.object.light_add(type='AREA',location=(0,-2,5.5)); bpy.context.object.name='large soft ceiling illumination'; bpy.context.object.data.energy=1000; bpy.context.object.data.shape='DISK'; bpy.context.object.data.size=7
bpy.ops.object.light_add(type='AREA',location=(-4,1,4)); bpy.context.object.data.energy=450; bpy.context.object.data.size=5
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
