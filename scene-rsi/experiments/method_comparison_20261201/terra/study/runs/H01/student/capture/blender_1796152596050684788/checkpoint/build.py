import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(8)
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm blush plaster',(.62,.48,.45),.9); floor=mat('Polished dark brown floor',(.075,.052,.045),.14); white=mat('White painted trim',(.8,.8,.78),.55); desk=mat('Charcoal laminate desktops',(.075,.073,.07),.48); chrome=mat('Brushed steel',(.42,.43,.42),.25,.72); black=mat('Charcoal chair shells',(.105,.108,.102),.43); wheelmat=mat('Caster rubber',(.045,.047,.045),.6); shade=mat('Beige fabric shade',(.53,.49,.43),.85)
def box(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bevel; mod.segments=2; o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma,verts=12):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
box('Floor',(0,0,-.08),(18,20,.16),floor)
box('Back wall',(0,5.0,2.3),(14,.12,4.6),wall)
box('Left wall',(-4.4,0,2.3),(.12,10,4.6),wall)
box('Back skirting',(0,4.90,.12),(8.8,.08,.23),white,.01)
box('Left skirting',(-4.31,0,.12),(.08,10,.23),white,.01)
# Low narrow cabinets flanking the rear of the room
for x in [-3.8,3.6]:
 box('White storage cabinet',(x,4.25,.61),(.65,.48,1.22),white,.018)
 for dx in [-.16,.16]:
  box('Cabinet door',(x+dx,3.997,.62),(.30,.018,1.12),white,.007)
  box('Door upper inset',(x+dx,3.984,1.13),(.24,.008,.018),chrome)
# floor lamps
for x in [-3.65,4.15]:
 rod('Lamp upright',(x,4.28,.03),(x,4.28,1.73),.018,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.22,radius2=.12,depth=.44,location=(x,4.28,1.78)); bpy.context.object.name='Tapered linen lampshade'; bpy.context.object.data.materials.append(shade)
# individual broad classroom tables
for y in [3.10,1.50,-.15,-1.85]:
 for x in [-2.65,-.45,1.75,3.95]:
  box('Dark rectangular tabletop',(x,y,.78),(2.16,.80,.065),desk,.012)
  for dx in [-.95,.95]:
   for dy in [-.30,.30]: rod('Table leg',(x+dx,y+dy,.03),(x+dx,y+dy,.75),.018,chrome)
# chair facing back wall; molded shell mesh with rounded perimeter and curved back
# local x across, y depth; back located at negative y (towards viewer)
def chair(x,y,ang=0):
 def pt(p):
  xx,yy,z=p; xx*=1.18; yy*=1.18; return (x+xx*math.cos(ang)-yy*math.sin(ang),y+xx*math.sin(ang)+yy*math.cos(ang),z)
 # seat curved footprint, joined to back surface
 verts=[(-.39,-.28,.47),(.39,-.28,.47),(-.42,.05,.44),(.42,.05,.44),(-.32,.35,.46),(.32,.35,.46),(-.37,-.30,.72),(.37,-.30,.72),(-.30,-.34,1.05),(.30,-.34,1.05),(-.22,-.32,1.12),(.22,-.32,1.12)]
 faces=[(0,1,3,2),(2,3,5,4),(0,6,7,1),(6,8,9,7),(8,10,11,9)]
 mesh=bpy.data.meshes.new('Molded seat mesh'); mesh.from_pydata([pt(v) for v in verts],[],faces); mesh.update(); ob=bpy.data.objects.new('Curved chair seat and back',mesh); s.collection.objects.link(ob); ob.data.materials.append(black); sol=ob.modifiers.new('Shell thickness','SOLIDIFY'); sol.thickness=.035; sub=ob.modifiers.new('Rounded shell','SUBSURF'); sub.levels=2
 for p in mesh.polygons:p.use_smooth=True
 rod('Chair center post',pt((0,0,.12)),pt((0,0,.45)),.035,chrome)
 for j in range(5):
  a=2*math.pi*j/5; ex=.39*math.cos(a); ey=.39*math.sin(a)
  rod('Five star chair spoke',pt((0,0,.13)),pt((ex,ey,.10)),.025,chrome)
  rod('Caster fork',pt((ex,ey,.10)),pt((ex,ey,.055)),.022,chrome)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,location=pt((ex,ey,.045))); w=bpy.context.object; w.name='Caster wheel'; w.scale=(.06,.045,.045); w.data.materials.append(wheelmat)
# chairs behind desks, with occasional foreground seats
for x,y in [(-2.6,2.55),(-.45,2.55),(1.75,2.55),(-2.65,.92),(-.45,.92),(1.75,.92),(-2.65,-.78),(-.45,-.78),(1.75,-.78),(-2.65,-2.60),(-.45,-2.60),(2.2,-2.60)]: chair(x,y,random.uniform(-.08,.08))
# broad soft sources
world=bpy.data.worlds.new('Soft ambient room') if not bpy.data.worlds else bpy.data.worlds[0]; s.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs['Color'].default_value=(.65,.59,.57,1); world.node_tree.nodes['Background'].inputs['Strength'].default_value=.65
def area(n,loc,power,size,target):
 data=bpy.data.lights.new(n,'AREA'); data.energy=power; data.shape='DISK'; data.size=size; obj=bpy.data.objects.new(n,data); s.collection.objects.link(obj); obj.location=loc; obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
area('Large ceiling softbox',(0,-1,5.7),1000,6,(0,2,0)); area('Rear fill',(-2,3,4.4),450,4,(0,1,0))
s.render.filepath='/app/final.png'; bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend'); bpy.ops.render.render(write_still=True)
