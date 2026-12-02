import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
# materials
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm blush plaster',(.63,.48,.44),.85); floor=mat('Dark polished brown floor',(.095,.065,.055),.12); white=mat('White trim',(.8,.79,.75),.45); top=mat('Charcoal tabletop',(.105,.1,.095),.55); edge=mat('Table dark edge',(.045,.043,.042),.45); chrome=mat('Brushed metal',(.43,.44,.43),.24,.8); black=mat('Chair dark shell',(.105,.11,.11),.4); wheel=mat('Caster rubber',(.025,.026,.026),.5); shade=mat('Warm linen shade',(.49,.43,.36),.9)
def box(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma,verts=16):
 a,b=Vector(a),Vector(b); d=b-a; bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=(a+b)/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
box('Reflective floor',(0,0,-.09),(15,18,.18),floor)
box('Back wall',(0,5.0,2.5),(14,.16,5),wall)
box('Left wall',(-4.7,0,2.5),(.16,10,5),wall)
box('Back skirting',(0,4.88,.16),(9.4,.1,.22),white,.01); box('Back skirting cap',(0,4.82,.29),(9.4,.12,.045),white,.01)
box('Left skirting',(-4.59,0,.16),(.1,10,.22),white,.01); box('Left skirting cap',(-4.53,0,.29),(.12,10,.045),white,.01)
# cabinets at wall ends
for x in [-3.6,3.55]:
 box('White storage cabinet',(x,4.48,.64),(.72,.48,1.28),white,.012)
 for dx in [-.18,.18]:
  box('Cabinet recessed front',(x+dx,4.228,.67),(.33,.018,1.16),white,.006)
  box('Cabinet door pull',(x+dx+.11,4.212,1.06),(.018,.018,.14),chrome,.004)
# floor lamps
for x in [-3.05,4.25]:
 rod('Lamp pole',(x,4.05,.05),(x,4.05,1.73),.025,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.22,depth=.025,location=(x,4.05,.035)); bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.26,radius2=.16,depth=.43,location=(x,4.05,1.82)); bpy.context.object.name='Tapered linen lampshade'; bpy.context.object.data.materials.append(shade)
# tables spaced along width and in rows
for y in [3.15,1.75,.25,-1.25]:
 for x in [-2.65,-.75,1.15,3.05]:
  box('Rectangular charcoal desk top',(x,y,.77),(1.85,.72,.065),top,.01)
  for dx in [-.79,.79]:
   for dy in [-.27,.27]: rod('Slim metal table leg',(x+dx,y+dy,.03),(x+dx,y+dy,.74),.025,chrome,12)
# chairs facing back wall, shell facing camera
def chair(x,y,angle=0):
 # local coords
 ca,sa=math.cos(angle),math.sin(angle)
 def p(dx,dy,z): return (x+ca*dx-sa*dy,y+sa*dx+ca*dy,z)
 # five star base
 rod('Chair central post',p(0,0,.12),p(0,0,.49),.035,chrome)
 for i in range(5):
  a=i*2*math.pi/5; dx=.34*math.cos(a); dy=.34*math.sin(a)
  rod('Five star base spoke',p(0,0,.12),p(dx,dy,.09),.028,chrome)
  rod('Caster fork',p(dx,dy,.1),p(dx,dy,.045),.023,chrome)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,location=p(dx,dy,.045)); o=bpy.context.object; o.name='Black caster'; o.scale=(.065,.045,.045); o.data.materials.append(wheel)
 # seat rounded with bevel
 seat=box('Moulded chair seat',p(0,0,.51),(.56,.53,.10),black,.10); seat.rotation_euler[2]=angle
 # back curved-ish ellipsoid panel behind seat, toward camera
 back=box('Rounded chair back',p(0,-.24,.83),(.55,.11,.66),black,.12); back.rotation_euler[2]=angle; back.rotation_euler[0]=math.radians(-8)
for x,y,a in [(-3.4,-2.1,-.35),(-1.05,-2.05,.1),(2.85,-2.1,-.15),(-2.65,.75,0),(-.7,.75,0),(1.4,.75,0),(-2.6,2.2,0),(-.45,2.2,0),(1.8,2.2,0),(-2.2,3.65,0),(.1,3.65,0),(2.5,3.65,0)]: chair(x,y,a)
# broad soft room lighting
world=s.world; world.color=(.35,.35,.35)
def area(loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area((0,-2,5.5),1100,7,(0,1,0)); area((-4,-1,4),500,5,(0,2,1)); area((3,3,4.5),450,4,(0,2,0))
# Bring the classroom forward in the fixed view and extend the walls beyond the frame.
for o in list(s.objects):
 if o.type == 'MESH' and o.name not in {'Reflective floor', 'Left wall', 'Left skirting', 'Left skirting cap'}:
  o.location.y -= 1.8
for name in ['Back wall','Left wall']:
 o=bpy.data.objects[name]; o.scale.z=2; o.location.z=5
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
