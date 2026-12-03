import bpy, math
from mathutils import Vector, Matrix
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
# Preserve initialized camera and render/color settings.
def mat(n,c,metal=0,rough=.5):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough; return m
wall=mat('Warm plaster',(.57,.46,.41),0,.85); white=mat('Ivory painted trim',(.8,.8,.77)); top=mat('Charcoal laminate',(.075,.073,.07),0,.48); chrome=mat('Brushed silver',(.55,.58,.58),.75,.23); gray=mat('Molded warm gray',(.13,.125,.115),0,.43); rubber=mat('Caster rubber',(.085,.09,.09),0,.4); floor=mat('Polished dark floor',(.045,.036,.032),.18,.12); shade=mat('Linen shades',(.49,.45,.37),0,.8)
def cube(n,loc,scale,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object;o.name=n;o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL');mod.width=bev;mod.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a);bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('Reflective floor',(0,0,-.07),(24,26,.14),floor)
cube('Back wall',(0,6,3.5),(22,.16,7),wall);cube('Left wall',(-5,0,3.5),(.16,12,7),wall)
cube('Back skirting',(0,5.87,.17),(10,.1,.25),white);cube('Left skirting',(-4.88,0,.17),(.1,12,.25),white)
# Fine floor tile seams
seam=mat('Subtle grout',(.065,.052,.045),.1,.25)
for x in range(-5,10):cube('Floor seam',(x,0,.002),(.008,20,.002),seam)
for y in range(-9,7):cube('Floor seam',(1,y,.003),(14,.008,.002),seam)
def desk(x,y):
 cube('Single dark tabletop',(x,y,1.62),(2.68,.94,.065),top,.012)
 for dx in [-1.22,1.22]:
  for dy in [-.36,.36]:rod('Slender metal desk leg',(x+dx,y+dy,.035),(x+dx,y+dy,1.59),.026,chrome)
for y in [-1.5,.7,2.9]:
 for x in [-2.75,.03,2.81]:desk(x,y)
def chair(x,y,angle):
 def tr(p):
  a=angle;return (x+p[0]*math.cos(a)-p[1]*math.sin(a),y+p[0]*math.sin(a)+p[1]*math.cos(a),p[2])
 # rounded seat and curved upright shell, local front -Y
 o=cube('Rounded molded seat',tr((0,0,.86)),(.70,.66,.105),gray,.095);o.rotation_euler[2]=angle
 verts=[];faces=[];N=20;M=12
 for j in range(M+1):
  t=j/M;z=.88+.69*t;w=.36*(1-.10*t)* (1-.13*max(0,(t-.8)/.2)**2)
  for i in range(N+1):
   u=2*i/N-1;verts.append(tr((w*u,.265+.12*t-.10*u*u,z-.045*u*u)))
 for j in range(M):
  for i in range(N):
   a=j*(N+1)+i;faces.append((a,a+1,a+N+2,a+N+1))
 me=bpy.data.meshes.new('Curved shell mesh');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('Curved chair back',me);s.collection.objects.link(o);o.data.materials.append(gray)
 for p in me.polygons:p.use_smooth=True
 mod=o.modifiers.new('Shell thickness','SOLIDIFY');mod.thickness=.035;mod=o.modifiers.new('Rounded shell rim','BEVEL');mod.width=.025;mod.segments=3
 rod('Chair piston',tr((0,0,.23)),tr((0,0,.83)),.047,chrome)
 for i in range(5):
  a=i*math.tau/5;ex=.43*math.cos(a);ey=.43*math.sin(a)
  rod('Five star base',tr((0,0,.28)),tr((ex,ey,.16)),.031,chrome)
  rod('Caster fork',tr((ex,ey,.10)),tr((ex,ey,.18)),.025,chrome)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=1,location=tr((ex,ey,.085)));o=bpy.context.object;o.name='Caster wheel';o.scale=(.07,.045,.07);o.data.materials.append(rubber)
for y in [-1.5,.7,2.9]:
 for i,x in enumerate([-2.75,.03,2.81]):chair(x,y-.83,[1.2,3.05,3.15][i] if y==-1.5 else 0)
# Bounded layout revision: move complete furniture assemblies together.
for obj in list(s.objects):
 if obj.type == 'MESH' and not obj.name.startswith(('Reflective floor','Back wall','Left wall','Back skirting','Left skirting','Floor seam')):
  obj.matrix_world = Matrix.Translation((0,-1.25,0)) @ Matrix.Diagonal((1.12,1,1,1)) @ obj.matrix_world
# back corner cupboards
for x in [-4.05,4.25]:
 cube('White storage cabinet',(x,3.72,.91),(.87,.47,1.82),white,.015)
 for dx in [-.212,.212]:
  cube('Cabinet door',(x+dx,3.465,.91),(.411,.035,1.72),white,.012)
  rod('Small cabinet handle',(x+dx+(.13 if dx<0 else -.13),3.425,.85),(x+dx+(.13 if dx<0 else -.13),3.425,1.00),.012,chrome)
for x in [-3.62,4.95]:
 rod('Lamp stem',(x,4.4,.04),(x,4.4,2.38),.022,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.24,radius2=.16,depth=.42,location=(x,4.4,2.45));bpy.context.object.name='Tapered lamp shade';bpy.context.object.data.materials.append(shade)
 bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.2,depth=.035,location=(x,4.4,.025));bpy.context.object.data.materials.append(chrome)
def area(n,loc,power,size,color,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.data.color=color;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft ceiling',(-1,-1,6),1250,7,(1,.87,.77),(0,1,0));area('Front fill',(1,-6,4.5),650,5,(1,.94,.88),(0,2,1))
s.world.color=(.22,.22,.22)
s.render.filepath='/app/final.png';s.render.threads_mode='FIXED';s.render.threads=8
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
