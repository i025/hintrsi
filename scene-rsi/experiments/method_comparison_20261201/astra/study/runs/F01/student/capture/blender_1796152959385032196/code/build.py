import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm blush plaster',(.58,.46,.40),.85)
white=mat('Ivory painted metal',(.78,.79,.76),.3)
top=mat('Charcoal laminate',(.075,.072,.068),.48)
chairmat=mat('Graphite molded shell',(.105,.10,.09),.36)
chrome=mat('Chrome chair bases',(.44,.47,.48),.2,.85)
rubber=mat('Caster rubber',(.055,.06,.06),.45)
floor=mat('Dark reflective floor',(.055,.041,.034),.105,.25)
shade=mat('Linen shades',(.49,.45,.37),.85)
def cube(n,loc,scale,m,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(m)
 if bevel: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,m):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(m); return o
cube('Glossy floor',(0,0,-.07),(25,25,.14),floor)
cube('Back wall',(0,5.8,4),(20,.16,8),wall)
cube('Left wall',(-4.9,-1,4),(.16,14,8),wall)
cube('Back baseboard',(0,5.68,.14),(20,.08,.28),white)
cube('Left baseboard',(-4.79,-1,.14),(.08,14,.28),white)
# faint floor board seams
seam=mat('Subtle floor joints',(.026,.022,.019),.18)
for x in range(-10,11): cube('Floor plank seam',(x*.7,0,.001),(.006,23,.002),seam)

def table(x,y):
 cube('Thin rectangular desktop',(x,y,1.48),(3.25,.86,.065),top,.008)
 for dx in [-1.49,1.49]:
  for dy in [-.32,.32]: rod('Slender white desk leg',(x+dx,y+dy,.04),(x+dx,y+dy,1.45),.027,white)

def chair(x,y,angle=0):
 def p(a,b,z): return (x+a*math.cos(angle)-b*math.sin(angle),y+a*math.sin(angle)+b*math.cos(angle),z)
 # continuous curved seat and back, front faces +y
 verts=[]; faces=[]
 sections=[(.37,.79,.34),(.25,.78,.40),(.05,.78,.42),(-.17,.81,.42),(-.32,.91,.41),(-.39,1.10,.39),(-.41,1.34,.36),(-.40,1.49,.31)]
 N=12
 for yy,z,w in sections:
  for i in range(N+1):
   u=2*i/N-1; verts.append(p(w*u,yy+.035*u*u,z+.055*u*u))
 for j in range(len(sections)-1):
  for i in range(N):
   a=j*(N+1)+i; faces.append((a,a+1,a+N+2,a+N+1))
 mesh=bpy.data.meshes.new('Molded shell mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('Curved armless chair shell',mesh); s.collection.objects.link(o); o.data.materials.append(chairmat)
 sub=o.modifiers.new('Smooth shell','SUBSURF'); sub.levels=2
 sol=o.modifiers.new('Shell thickness','SOLIDIFY'); sol.thickness=.025
 for f in mesh.polygons:f.use_smooth=True
 rod('Seat lift column',p(0,0,.18),p(0,0,.77),.044,chrome)
 for k in range(5):
  a=k*math.tau/5; ex=.39*math.cos(a); ey=.39*math.sin(a)
  rod('Five star base',p(0,0,.22),p(ex,ey,.15),.028,chrome)
  rod('Caster fork',p(ex,ey,.08),p(ex,ey,.17),.025,chrome)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=1,location=p(ex,ey,.075)); o=bpy.context.object; o.name='Caster wheel'; o.scale=(.065,.045,.065); o.data.materials.append(rubber)
for y in [-1.5,.55,2.6]:
 for x in [-2.85,.50,3.85]:
  table(x,y)
  if y == -1.5: chair(x,y-.85,.12 if x==-1.65 else -.06)
  else:
   before=set(s.objects)
   chair(x,y+.65,math.pi)
   for ob in set(s.objects)-before:
    ob.location.z *= 1.16
    ob.scale.z *= 1.16
# tall narrow white storage units at back sides
for x in [-5.6,3.9]:
 cube('White storage cabinet',(x,3.35,.98),(.83,.48,1.96),white,.018)
 for dx in [-.205,.205]:
  cube('Cabinet door',(x+dx,3.095,1.0),(.394,.035,1.84),white,.008)
  cube('Recessed cabinet panel',(x+dx,3.07,1.04),(.31,.012,1.60),white,.006)
for x in [-4.55,4.9]:
 y=4.0
 rod('Lamp stem',(x,y,.08),(x,y,2.52),.023,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.22,depth=.04,location=(x,y,.04)); bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.27,radius2=.18,depth=.43,location=(x,y,2.58)); bpy.context.object.name='Tapered linen lampshade'; bpy.context.object.data.materials.append(shade)

def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.name=n; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft window',(-3,-4,6),1500,5,(0,1,0))
area('Ceiling bounce',(3,1,6),700,4,(0,1,0))
s.world.use_nodes=True; s.world.node_tree.nodes['Background'].inputs[0].default_value=(.65,.60,.55,1); s.world.node_tree.nodes['Background'].inputs[1].default_value=.35
# Bounded composition revision: move the room assembly, not the official camera.
for o in list(s.objects):
 if o.type == 'MESH' and o.name != 'Glossy floor' and not o.name.startswith('Floor plank seam'):
  o.location.x += 1.5
  o.location.y -= 1.6
  if o.name.startswith(('Lamp stem','Tapered linen lampshade')):
   if o.name.startswith('Lamp stem'):
    o.scale.z *= .83
    o.location.z -= .20
   else: o.location.z -= .42
floor.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.022,.016,.013,1)
floor.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.065
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
