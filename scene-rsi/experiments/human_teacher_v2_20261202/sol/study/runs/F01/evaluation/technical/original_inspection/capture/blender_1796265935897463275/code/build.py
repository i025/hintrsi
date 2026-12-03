import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(3)
def mat(n,c,metal=0,rough=.5):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough; return m
wall=mat('Warm plaster',(0.57,.46,.40),0,.85); white=mat('Ivory enamel',(.78,.79,.76),0,.35); top=mat('Charcoal desktops',(.085,.083,.078),0,.55); chairmat=mat('Warm gray molded plastic',(.18,.175,.16),0,.4); chrome=mat('Polished steel',(.48,.51,.51),.85,.2); rubber=mat('Caster gray',(.12,.14,.14),.25,.35); floor=mat('Dark polished floor',(.045,.034,.029),.35,.10); shade=mat('Linen shades',(.53,.49,.40),0,.85)
def cube(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object;o.name=n;o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(ma)
 if bevel: b=o.modifiers.new('Soft edges','BEVEL');b.width=bevel;b.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,verts=20):
 d=Vector(b)-Vector(a);bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('Floor',(0,0,-.08),(24,25,.16),floor)
# subtle seams in polished square tiles
seam=mat('Tile seams',(.065,.055,.047),.2,.25)
for x in range(-10,12):cube('Floor joint',(x*1.4,0,.002),(.006,24,.003),seam)
for y in range(-8,10):cube('Floor joint',(0,y*1.4,.002),(24,.006,.003),seam)
cube('Rear wall',(0,5.3,4),(19,.18,8),wall);cube('Left wall',(-5.5,-1,4),(.18,13,8),wall)
for z,h in [(.13,.24),(.32,.045)]:
 cube('Left baseboard',(-5.38,-1,z),(.08,13,h),white);cube('Rear baseboard',(0,5.18,z),(19,.08,h),white)
def table(x,y):
 cube('Thin dark rectangular desk',(x,y,1.53),(2.45,.92,.065),top,.012)
 for dx in [-1.10,1.10]:
  for dy in [-.33,.33]:cyl('Slim pale desk leg',(x+dx,y+dy,.03),(x+dx,y+dy,1.5),.028,white)
for y in [-1.15,1.0,3.12]:
 for x in [-3.1,-.58,1.94]:table(x,y)
# molded office chair shell: continuous curved seat and back, rounded outline
# chair faces away from camera toward rear wall
def chair(x,y,angle=0):
 def pt(a,b,c):return (x+a*math.cos(angle)-b*math.sin(angle),y+a*math.sin(angle)+b*math.cos(angle),c)
 # shell cross section from forward lip to high back
 profile=[(.39,.89),(.26,.86),(.05,.84),(-.18,.87),(-.32,.96),(-.39,1.15),(-.43,1.40),(-.43,1.60)]
 verts=[]; N=16
 for j,(yy,z) in enumerate(profile):
  width=.40 if j<5 else (.38 if j<7 else .33)
  for k in range(N+1):
   t=-1+2*k/N; verts.append(pt(width*t,yy+.035*t*t,z+.035*t*t-(.04*t*t if j==7 else 0)))
 faces=[]
 for j in range(len(profile)-1):
  for k in range(N):a=j*(N+1)+k;faces.append((a,a+1,a+N+2,a+N+1))
 me=bpy.data.meshes.new('Curved shell mesh');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('Sculpted armless chair shell',me);s.collection.objects.link(o);o.data.materials.append(chairmat)
 for p in me.polygons:p.use_smooth=True
 sub=o.modifiers.new('Smooth molded shell','SUBSURF');sub.levels=2;sol=o.modifiers.new('Plastic thickness','SOLIDIFY');sol.thickness=.035
 cyl('Seat pedestal',pt(0,0,.22),pt(0,0,.83),.043,chrome)
 for k in range(5):
  a=k*math.tau/5+.15;dx=.40*math.cos(a);dy=.40*math.sin(a)
  cyl('Five star chrome spoke',pt(0,0,.23),pt(dx,dy,.17),.027,chrome)
  cyl('Caster stem',pt(dx,dy,.11),pt(dx,dy,.18),.024,chrome)
  # wheel axle along local x
  p=pt(dx,dy,.085);cyl('Caster wheel',(p[0]-.045,p[1],p[2]),(p[0]+.045,p[1],p[2]),.065,rubber)
for y in [-2.05,.10,2.22]:
 for x in [-3.1,-.58,1.94]:chair(x,y,random.uniform(-.15,.15))
def cabinet(x,y):
 cube('White tall storage cabinet',(x,y,.95),(.94,.44,1.90),white,.015)
 for dx in [-.225,.225]:
  cube('Inset cabinet door',(x+dx,y-.235,.96),(.435,.025,1.78),white,.006)
  cube('Door recessed panel',(x+dx,y-.253,1.02),(.34,.013,1.52),white,.003)
  cyl('Small cabinet pull',(x+dx+(.12 if dx<0 else -.12),y-.28,.92),(x+dx+(.12 if dx<0 else -.12),y-.28,1.04),.009,chrome)
cabinet(-4.65,2.0);cabinet(4.05,3.42)
def lamp(x,y):
 cyl('Lamp base',(x,y,.025),(x,y,.065),.25,chrome);cyl('Tall lamp stem',(x,y,.06),(x,y,2.58),.023,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.27,radius2=.18,depth=.44,location=(x,y,2.61));bpy.context.object.name='Tapered linen lampshade';bpy.context.object.data.materials.append(shade)
lamp(-4.65,3.0);lamp(4.65,4.0)
# Bring the room furnishings closer to match the reference framing.
for o in list(s.objects):
 if o.type == 'MESH' and not any(o.name.startswith(n) for n in ['Floor','Rear wall','Left wall','Left baseboard','Rear baseboard']):
  o.location.x += 1.0
  o.location.y -= 2.0
for o in s.objects:
 if o.name.startswith('Left wall') or o.name.startswith('Left baseboard'): o.location.x += 1.2
# Keep the floor glossy but reduce the overly prominent tile grid.
for o in s.objects:
 if o.name.startswith('Floor joint'): o.hide_render=True
s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.65,.60,.55,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.55
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft ceiling light',(0,-1,6.5),1300,7,(0,1,0));area('Soft front fill',(-3,-5,4.5),450,5,(0,2,1))
s.render.filepath='/app/final.png';s.render.threads_mode='FIXED';s.render.threads=8
s.cycles.samples=40
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
