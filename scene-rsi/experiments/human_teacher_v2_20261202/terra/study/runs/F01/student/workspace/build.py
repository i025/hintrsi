import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
# retain official camera and render settings
for o in list(bpy.data.objects):
    if o != s.camera: bpy.data.objects.remove(o, do_unlink=True)
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm blush plaster',(.63,.49,.46),.85); floor=mat('dark polished floor',(.105,.065,.055),.15); white=mat('painted white',(.78,.78,.76),.45); top=mat('charcoal laminate',(.075,.072,.071),.48); chairmat=mat('moulded charcoal chair',(.11,.105,.105),.42); metal=mat('chrome steel',(.37,.39,.40),.22,.8); black=mat('caster rubber',(.028,.03,.032),.45); shade=mat('beige linen shade',(.43,.38,.33),.8)
def box(n,loc,dim,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bevel; mod.segments=2; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,verts=16):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
# room
box('reflective floor',(0,1,-.07),(18,22,.12),floor)
box('back wall',(0,5.7,2.5),(18,.12,5.1),wall)
box('left wall',(-5.2,0,2.5),(.12,12,5.1),wall)
box('back skirting',(0,5.6,.11),(18,.07,.22),white,.015)
box('left skirting',(-5.11,0,.11),(.07,11.3,.22),white,.015)
# table groups across three rows
def table(x,y,w=2.18,depth=.72):
 box('dark rectangular desktop',(x,y,.77),(w,depth,.045),top,.012)
 for dx in [-w/2+.11,w/2-.11]:
  for dy in [-depth/2+.09,depth/2-.09]: cyl('slender silver table leg',(x+dx,y+dy,.04),(x+dx,y+dy,.75),.022,metal,12)
# rows
for y in [3.1,1.35,-.55]:
 for x in [-2.45,0,2.45]: table(x,y,w=2.35,depth=.82)
# chair seat mesh curved bucket using ellipsoidal rounded forms
def chair(x,y,angle=0):
 # chair faces toward back wall +y, back on near side
 def uv(n,loc,scale,ma):
  bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,location=loc); o=bpy.context.object; o.name=n; o.scale=scale; o.data.materials.append(ma); bpy.ops.object.shade_smooth(); return o
 # seat shell
 uv('rounded seat',(x,y,.49),(.39,.38,.07),chairmat)
 # upright back curved ellipsoid
 back=uv('rounded chair back',(x,y-.29,.79),(.38,.075,.39),chairmat); back.rotation_euler[0]=-.13
 cyl('chair central piston',(x,y,.12),(x,y,.49),.035,metal)
 for j in range(5):
  a=j*2*math.pi/5+.2; ex=x+.37*math.cos(a); ey=y+.37*math.sin(a)
  cyl('five star chair base',(x,y,.12),(ex,ey,.095),.027,metal)
  cyl('caster stem',(ex,ey,.095),(ex,ey,.045),.022,metal)
  uv('black rolling caster',(ex,ey,.04),(.065,.044,.04),black)
for y in [2.55,.78,-1.18]:
 for x in [-2.4,.05,2.5]: chair(x,y)
# cabinets on side of room
for x,y in [(-4.55,3.65),(4.45,4.35)]:
 box('white storage cabinet',(x,y,.58),(.70,.45,1.16),white,.015)
 for dx in [-.175,.175]:
  box('cabinet door',(x+dx,y-.235,.60),(.33,.018,1.08),white,.008)
  box('cabinet handle',(x+dx+(.10 if dx<0 else -.10),y-.25,.93),(.025,.02,.12),metal,.006)
# floor lamps
for x,y in [(-4.15,4.3),(4.95,4.65)]:
 cyl('lamp base',(x,y,.02),(x,y,.045),.18,metal); cyl('lamp stem',(x,y,.045),(x,y,1.53),.018,metal)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.23,radius2=.13,depth=.37,location=(x,y,1.58)); bpy.context.object.name='tapered fabric lampshade'; bpy.context.object.data.materials.append(shade)
# lighting
world=s.world or bpy.data.worlds.new('World'); s.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs['Color'].default_value=(.8,.73,.70,1); world.node_tree.nodes['Background'].inputs['Strength'].default_value=.65
for loc,power,size in [((0,-1,5.5),900,5),((-4,2,4),500,4),((4,3,4),450,4)]:
 bpy.ops.object.light_add(type='AREA',location=loc); l=bpy.context.object; l.data.energy=power; l.data.shape='DISK'; l.data.size=size; l.rotation_euler=(Vector((0,2,0))-l.location).to_track_quat('-Z','Y').to_euler()
s.cycles.samples=32
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
