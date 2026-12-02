import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,metal=0,rough=.5):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough;return m
wall=mat('Warm plaster',(.58,.46,.40)); white=mat('Ivory enamel',(.76,.78,.75)); top=mat('Charcoal laminate',(.075,.072,.069)); chrome=mat('Polished aluminum',(.48,.52,.53),.8,.22); shell=mat('Graphite molded chair',(.12,.12,.112),0,.38); rubber=mat('Caster rubber',(.045,.047,.044),0,.48); shade=mat('Linen shades',(.51,.46,.37)); floor=mat('Glossy dark brown floor',(.095,.065,.051),.15,.095)
def cube(n,loc,dim,m,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m)
 if bevel: q=o.modifiers.new('Soft edges','BEVEL');q.width=bevel;q.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,m):
 d=Vector(b)-Vector(a);bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(m);return o
cube('Floor',(0,0,-.065),(26,28,.13),floor)
cube('Back wall',(0,5.2,3.5),(22,.15,7),wall);cube('Left wall',(-5.4,-2,3.5),(.15,14.5,7),wall)
cube('Left skirting',(-5.29,-2,.16),(.08,14.4,.19),white);cube('Back skirting',(0,5.09,.16),(10.7,.07,.19),white)
for y in [-1.1,1.15,3.35]:
 for x in [-3.15,-.05,3.05]:
  cube('Tabletop',(x,y,1.47),(3.04,1.03,.065),top,.012)
  for dx in [-1.38,1.38]:
   for dy in [-.40,.40]:rod('White table leg',(x+dx,y+dy,.03),(x+dx,y+dy,1.44),.027,white)
  for dy in [-.40,.40]:cube('Underframe',(x,y+dy,1.37),(2.84,.035,.055),chrome)

def chair(x,y,angle):
 # local seat front points toward negative Y, back at positive Y
 def tr(p):
  a,b,z=p;return (x+a*math.cos(angle)-b*math.sin(angle),y+a*math.sin(angle)+b*math.cos(angle),z)
 verts=[];faces=[]
 # continuous rounded seat-to-back shell with flared outline
 profile=[(-.40,.79),(-.30,.76),(-.10,.755),(.12,.77),(.29,.85),(.36,1.03),(.38,1.28),(.36,1.53),(.33,1.61)]
 for j,(yy,z) in enumerate(profile):
  width=[.35,.41,.43,.43,.42,.41,.395,.36,.30][j]
  for i in range(13):
   u=(i-6)/6;verts.append(tr((u*width,yy,z+.065*u*u)))
 for j in range(len(profile)-1):
  for i in range(12):k=j*13+i;faces.append((k,k+1,k+14,k+13))
 mesh=bpy.data.meshes.new('Curved shell mesh');mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new('Single curved chair shell',mesh);s.collection.objects.link(o);o.data.materials.append(shell)
 for p in mesh.polygons:p.use_smooth=True
 sub=o.modifiers.new('Smooth molded contour','SUBSURF');sub.levels=2
 so=o.modifiers.new('Shell thickness','SOLIDIFY');so.thickness=.026
 rod('Gas lift',tr((0,0,.23)),tr((0,0,.76)),.047,chrome)
 for i in range(5):
  a=i*math.tau/5+.2;end=(.40*math.cos(a),.40*math.sin(a),.14)
  rod('Star base spoke',tr((0,0,.25)),tr(end),.028,chrome)
  rod('Wheel stem',tr(end),tr((end[0],end[1],.09)),.021,chrome)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=1,location=tr((end[0],end[1],.075)));w=bpy.context.object;w.name='Caster';w.scale=(.064,.045,.064);w.data.materials.append(rubber)
for y in [3.95,1.78]:
 for x in [-3.1,0,3.1]:chair(x,y,.03)
chair(-4.0,-1.9,-.75);chair(-.85,-2.05,.15);chair(3.65,-2.15,.18)
for x in [-4.55,4.60]:
 cube('Tall white cabinet',(x,3.2,1.04),(.90,.55,2.08),white,.018)
 for dx in [-.22,.22]:
  cube('Recessed door',(x+dx,2.912,1.08),(.405,.025,1.91),white,.008)
  cube('Door handle',(x+dx+(.12 if dx<0 else -.12),2.88,1.05),(.018,.035,.14),chrome,.004)
for x in [-4.45,5.12]:
 rod('Lamp upright',(x,3.85,.05),(x,3.85,2.65),.025,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.30,radius2=.20,depth=.46,location=(x,3.85,2.65));bpy.context.object.data.materials.append(shade)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.22,depth=.035,location=(x,3.85,.025));bpy.context.object.data.materials.append(chrome)
# broad diffuse indoor illumination
s.world.color=(.25,.25,.25)
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);l=bpy.context.object;l.name=n;l.data.energy=power;l.data.shape='DISK';l.data.size=size;l.rotation_euler=(Vector(target)-l.location).to_track_quat('-Z','Y').to_euler()
area('Large ceiling softbox',(0,-.8,6.3),1250,7,(0,1,0));area('Front window',(-1,-5,4.5),450,5,(0,1,1))
s.render.filepath='/app/final.png';s.render.threads_mode='FIXED';s.render.threads=8
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
