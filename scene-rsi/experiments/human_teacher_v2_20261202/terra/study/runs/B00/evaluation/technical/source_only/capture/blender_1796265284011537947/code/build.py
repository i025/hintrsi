import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
for o in list(bpy.data.objects):
    if o != s.camera: bpy.data.objects.remove(o, do_unlink=True)
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm blush plaster',(.61,.46,.43),.9); floor=mat('dark glossy brown floor',(.105,.068,.055),.13); white=mat('white painted trim',(.78,.78,.76),.45); tabletop=mat('charcoal laminate',(.095,.09,.09),.48); metal=mat('brushed steel',(.39,.4,.4),.25,.75); dark=mat('chair dark grey',(.105,.105,.105),.42); rubber=mat('caster black',(.025,.025,.025),.6); shade=mat('linen shades',(.49,.43,.37),.9)
def cube(n,loc,scale,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bev; mod.segments=2; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,verts=16):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
cube('floor',(0,0,-.1),(18,18,.2),floor)
cube('back wall',(0,5.1,2.8),(18,.15,5.6),wall)
cube('left wall',(-5.2,0,2.8),(.15,10.3,5.6),wall)
cube('back baseboard',(0,5.0,.14),(10.4,.09,.28),white,.015)
cube('left baseboard',(-5.1,0,.14),(.09,10,.28),white,.015)
# classroom desks, three long aligned rows
def desk(x,y,w=2.55,depth=.7):
 cube('dark tabletop',(x,y,.77),(w,depth,.055),tabletop,.012)
 for dx in [-w/2+.10,w/2-.10]:
  for dy in [-depth/2+.08,depth/2-.08]: cyl('slender metal table leg',(x+dx,y+dy,.04),(x+dx,y+dy,.745),.025,metal,12)
for y in [3.45,1.9,.25]:
 for x in [-2.75,-.05,2.65]: desk(x,y)
# chairs face the back wall; curved bucket shape created as bands
def chair(x,y,ang=0):
 def tr(p):
  a=ang; return (x+p[0]*math.cos(a)-p[1]*math.sin(a),y+p[0]*math.sin(a)+p[1]*math.cos(a),p[2])
 cyl('chair central stem',tr((0,0,.13)),tr((0,0,.52)),.035,metal)
 for i in range(5):
  a=i*math.tau/5; end=(.38*math.cos(a),.38*math.sin(a),.1); cyl('five star chair foot',tr((0,0,.13)),tr(end),.025,metal,10)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=1,location=tr((end[0],end[1],.07))); o=bpy.context.object; o.name='caster wheel'; o.scale=(.055,.038,.055); o.data.materials.append(rubber)
 # chair curved shell seat and back, front is negative y
 verts=[]; faces=[]
 # profile across depth, rises behind (positive y); edges curl upward
 profile=[(-.36,.51),(-.25,.49),(0,.48),(.22,.51),(.30,.59),(.32,.78),(.32,1.02),(.28,1.13)]
 for j,(yy,z) in enumerate(profile):
  for i in range(9):
   xx=(i-4)*.065; edge=(abs(i-4)/4)**2*.07; verts.append(tr((xx,yy,z+edge)))
 for j in range(len(profile)-1):
  for i in range(8):
   a=j*9+i; faces.append((a,a+1,a+10,a+9))
 mesh=bpy.data.meshes.new('molded chair shell mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('molded charcoal chair',mesh); s.collection.objects.link(o); o.data.materials.append(dark)
 sol=o.modifiers.new('shell thickness','SOLIDIFY'); sol.thickness=.025; sub=o.modifiers.new('rounded shell','SUBSURF'); sub.levels=2
 for p in mesh.polygons: p.use_smooth=True
for x,y,a in [(-3.5,-.75,-.35),(-.9,-.85,-.15),(2.65,-1.1,.1),(-2.3,1.05,0),(.2,1.05,0),(2.8,1.05,0),(-2.4,2.65,0),(.15,2.65,0),(2.8,2.65,0)]: chair(x,y,a+math.pi)
# Bring classroom furnishings closer to the fixed camera for the reference framing.
for obj in list(s.objects):
 if obj.name.startswith(('dark tabletop','slender metal table leg','chair central stem','five star chair foot','caster wheel','molded charcoal chair')):
  obj.location.y -= 1.35
# white narrow storage cabinets
for x in [-4.35,4.1]:
 cube('white storage cabinet',(x,4.55,.65),(.74,.48,1.3),white,.01)
 cube('cabinet front left',(x-.19,4.295,.65),(.35,.02,1.2),white,.008); cube('cabinet front right',(x+.19,4.295,.65),(.35,.02,1.2),white,.008)
# freestanding floor lamps
for x,y in [(-3.85,4.35),(4.65,3.85)]:
 cyl('lamp pole',(x,y,.06),(x,y,1.65),.018,metal)
 cyl('lamp foot',(x,y,.035),(x,y,.06),.17,metal)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.23,radius2=.12,depth=.43,location=(x,y,1.77)); bpy.context.object.name='tapered fabric lampshade'; bpy.context.object.data.materials.append(shade)
# broad soft studio lighting
world=s.world or bpy.data.worlds.new('World'); s.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs['Color'].default_value=(.8,.72,.7,1); world.node_tree.nodes['Background'].inputs['Strength'].default_value=.7
def area(loc,power,size):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector((0,1,0))-o.location).to_track_quat('-Z','Y').to_euler()
area((0,-2,6),850,7); area((-4,1,4),400,5); area((4,4,5),500,4)
s.cycles.samples=32
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
