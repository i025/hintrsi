import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(4)
def mat(n,c,metal=0,rough=.5):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough; return m
wall=mat('Warm blush plaster',(.57,.46,.41),0,.85); white=mat('Ivory paint',(.78,.79,.76),0,.4); top=mat('Charcoal desktop',(.075,.073,.07),0,.55); chrome=mat('Polished steel',(.5,.53,.53),.85,.21); shell=mat('Graphite chair shell',(.105,.104,.095),0,.45); wheel=mat('Caster rubber',(.065,.07,.068),0,.55); floor=mat('Dark reflective tiles',(.075,.061,.055),.35,.095); shade=mat('Taupe lampshade',(.47,.43,.35),0,.85)
def cube(n,loc,dim,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bev; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
cube('Floor',(0,0,-.06),(24,26,.12),floor)
# fine tile joints
joint=mat('Tile seams',(.11,.09,.08),0,.3)
for x in range(-10,11): cube('Tile joint',(x,0,.001),(.007,24,.002),joint)
for y in range(-10,11): cube('Tile joint',(0,y,.002),(24,.007,.002),joint)
cube('Back wall',(0,5.8,3.4),(19,.16,6.8),wall); cube('Left wall',(-5.4,-1,3.4),(.16,14,6.8),wall)
cube('Left baseboard',(-5.29,-1,.19),(.06,14,.21),white); cube('Back baseboard',(0,5.69,.19),(19,.06,.21),white)
# nine desks three rows
for y in [-1.65,.65,2.95]:
 for x in [-3.65,-.75,2.15]:
  cube('Thin dark rectangular desk',(x,y,1.69),(2.83,1.02,.065),top,.012)
  for dx in [-1.27,1.27]:
   for dy in [-.39,.39]: rod('White tubular desk leg',(x+dx,y+dy,.035),(x+dx,y+dy,1.66),.027,white)
  for dy in [-.4,.4]: rod('Under top frame',(x-1.28,y+dy,1.59),(x+1.28,y+dy,1.59),.025,white)
# chairs molded seat and rounded back custom quad grid

def chair(x,y,ang=0):
 def tr(p):
  a,b,z=p; return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 def surf(n,rows):
  verts=[tr(v) for row in rows for v in row]; nr=len(rows); nc=len(rows[0]); faces=[]
  for j in range(nr-1):
   for i in range(nc-1): k=j*nc+i; faces.append((k,k+1,k+nc+1,k+nc))
  me=bpy.data.meshes.new(n); me.from_pydata(verts,[],faces); me.update(); o=bpy.data.objects.new(n,me); s.collection.objects.link(o); o.data.materials.append(shell)
  sol=o.modifiers.new('Shell thickness','SOLIDIFY'); sol.thickness=.027
  sub=o.modifiers.new('Smooth molded shell','SUBSURF'); sub.levels=2
  for p in me.polygons:p.use_smooth=True
 # chair faces toward positive y, back behind
 rows=[]
 for j in range(7):
  v=j/6; yy=-.38+v*.83; w=.43 if j not in [0,6] else .37
  rows.append([(i/6*2-1)*w for i in range(7)])
  rows[-1]=[(xx,yy,.94+.055*(xx/.43)**2+.025*(v-.5)**2) for xx in rows[-1]]
 surf('Curved seat',rows)
 rows=[]
 for j in range(8):
  t=j/7; w=.43+.035*math.sin(t*math.pi)-.045*t*t
  if j==7:w-=.045
  rows.append([((i/8*2-1)*w,-.36-.17*t+.09*(i/8*2-1)**2, .97+.82*t) for i in range(9)])
 surf('Rounded chair back',rows)
 rod('Gas lift',tr((0,0,.24)),tr((0,0,.94)),.048,chrome)
 for i in range(5):
  a=2*math.pi*i/5; ex=.43*math.cos(a); ey=.43*math.sin(a)
  rod('Five star base',tr((0,0,.26)),tr((ex,ey,.15)),.035,chrome)
  rod('Caster stem',tr((ex,ey,.09)),tr((ex,ey,.17)),.022,chrome)
  # paired small casters
  for dd in [-.032,.032]:
   p=tr((ex+dd,ey,.085)); o=rod('Caster wheel',(p[0]-.025,p[1],p[2]),(p[0]+.025,p[1],p[2]),.065,wheel)
for y in [-2.5,-.2,2.1]:
 for x in [-3.65,-.75,2.15]:chair(x,y,random.uniform(-.12,.12))
# cabinets at sides
for x in [-4.8,4.05]:
 y=2.45
 cube('White storage cabinet',(x,y,1.13),(.85,.58,2.26),white,.018)
 for dx in [-.205,.205]:
  cube('Inset cabinet door',(x+dx,y-.306,1.16),(.39,.035,2.12),white,.008)
  cube('Door recessed panel',(x+dx,y-.329,1.18),(.30,.012,1.94),white,.008)
  rod('Cabinet handle',(x+dx+(.13 if dx<0 else -.13),y-.36,1.06),(x+dx+(.13 if dx<0 else -.13),y-.36,1.23),.012,chrome)
for x in [-4.35,4.85]:
 y=3.25
 rod('Lamp pole',(x,y,.08),(x,y,2.65),.023,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.24,depth=.035,location=(x,y,.04)); bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.30,radius2=.20,depth=.47,location=(x,y,2.64)); bpy.context.object.name='Fabric tapered lampshade'; bpy.context.object.data.materials.append(shade)
# Bounded layout revision: move furnishings closer within the fixed view
for o in list(s.objects):
 if o.type == 'MESH' and not any(o.name.startswith(n) for n in ['Floor','Tile joint','Back wall','Left wall','Left baseboard','Back baseboard']):
  o.location.x += 1.25
  o.location.y -= 1.65
for o in s.objects:
 if o.name.startswith('Tile joint'): o.hide_render=True
# broad soft illumination
s.world.use_nodes=True; s.world.node_tree.nodes['Background'].inputs[0].default_value=(.65,.60,.55,1); s.world.node_tree.nodes['Background'].inputs[1].default_value=.55
def area(loc,power,size):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector((0,1,0))-o.location).to_track_quat('-Z','Y').to_euler()
area((0,-3,6),1100,7); area((-3,2,5),450,5)
s.render.image_settings.file_format='PNG'; s.render.filepath='/app/final.png'; s.cycles.samples=32; s.cycles.use_denoising=True
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend'); bpy.ops.render.render(write_still=True)
