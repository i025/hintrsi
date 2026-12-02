import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm plaster',(0.59,.47,.41),.86); white=mat('Ivory painted supports',(.76,.77,.74),.32); top=mat('Charcoal desktops',(.065,.062,.06),.38); chairmat=mat('Graphite molded chair',(.105,.105,.098),.43); chrome=mat('Brushed chrome',(.42,.47,.48),.23,.8); rubber=mat('Caster rubber',(.065,.072,.07),.5); shade=mat('Linen lampshade',(.50,.47,.40),.85); floor=mat('Polished dark floor',(.105,.078,.064),.095)
def cube(n,loc,scale,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bev; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('Floor',(0,0,-.09),(30,30,.18),floor)
cube('Back wall',(0,5.2,4.5),(22,.15,9),wall)
cube('Left wall',(-5.4,0,4.5),(.15,16,9),wall)
cube('Back skirting',(0,5.08,.14),(22,.075,.28),white,.015)
cube('Left skirting',(-5.29,0,.14),(.075,16,.28),white,.015)
for y in [-2.5,0,2.4]:
 for x in [-3.25,0,3.25]:
  cube('Thin rectangular desktop',(x,y,1.65),(3.16,1.05,.075),top,.012)
  for dx in [-1.42,1.42]:
   for dy in [-.40,.40]:rod('Pale desk leg',(x+dx,y+dy,.02),(x+dx,y+dy,1.62),.035,white)
  for dy in [-.4,.4]:cube('Under top rail',(x,y+dy,1.53),(2.9,.035,.1),white)

def chair(x,y,angle):
 def pt(a,b,z):return (x+a*math.cos(angle)-b*math.sin(angle),y+a*math.sin(angle)+b*math.cos(angle),z)
 # Smooth continuous molded seat and back, facing local positive Y
 profile=[(.47,.91),(.35,.89),(.10,.88),(-.18,.91),(-.37,1.03),(-.44,1.22),(-.48,1.46),(-.51,1.66),(-.52,1.72)]
 widths=[.45,.52,.54,.54,.53,.52,.50,.46,.37]
 vs=[]; fs=[]; N=16
 for j,((yy,zz),w) in enumerate(zip(profile,widths)):
  for i in range(N+1):
   u=-1+2*i/N; z=zz+(.075*u*u if j<5 else -.08*u*u)+(max(0,zz-1.03)*.42 if y> -3 else 0); by=yy+(.13*u*u if j>3 else 0); vs.append(pt(u*w,by,z))
 for j in range(len(profile)-1):
  for i in range(N):a=j*(N+1)+i;fs.append((a,a+1,a+N+2,a+N+1))
 me=bpy.data.meshes.new('Molded shell mesh');me.from_pydata(vs,[],fs);me.update();o=bpy.data.objects.new('Curved single-piece chair shell',me);s.collection.objects.link(o);o.data.materials.append(chairmat)
 sub=o.modifiers.new('Smooth shell','SUBSURF');sub.levels=2; sol=o.modifiers.new('Shell thickness','SOLIDIFY');sol.thickness=.035
 for p in me.polygons:p.use_smooth=True
 rod('Chair gas column',pt(0,0,.22),pt(0,0,.89),.055,chrome)
 for k in range(5):
  a=k*2*math.pi/5;xx=.46*math.cos(a);yy=.46*math.sin(a)
  rod('Five star base',pt(0,0,.27),pt(xx,yy,.17),.035,chrome)
  rod('Caster stem',pt(xx,yy,.12),pt(xx,yy,.19),.025,chrome)
  p=pt(xx,yy,.09);o=rod('Caster wheel',(p[0]-.045,p[1],p[2]),(p[0]+.045,p[1],p[2]),.085,rubber)
for row,y in enumerate([-3.45,-.95,1.45]):
 for col,x in enumerate([-3.25,0,3.25]):chair(x,y,[.55,.28,-.18][col] if row==0 else math.pi)
for x,y in [(-4.6,1.8),(4.65,3.15)]:
 cube('White storage cabinet',(x,y,1.04),(1.0,.52,2.08),white,.025)
 for dx in [-.245,.245]:
  cube('Recessed cabinet door',(x+dx,y-.274,1.05),(.45,.035,1.94),white,.015)
  rod('Cabinet handle',(x+dx+(.13 if dx<0 else -.13),y-.31,.99),(x+dx+(.13 if dx<0 else -.13),y-.31,1.13),.012,chrome)
for x,y in [(-4.0,2.95),(5.45,3.45)]:
 rod('Floor lamp stem',(x,y,.08),(x,y,2.75),.025,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.32,radius2=.22,depth=.55,location=(x,y,2.86));bpy.context.object.name='Tapered linen shade';bpy.context.object.data.materials.append(shade)
 rod('Lamp foot',(x,y,.035),(x,y,.07),.25,chrome)
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft window',(-3,-4,6),1600,7,(0,0,0));area('Ceiling fill',(2,1,6),900,6,(0,0,0))
s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.55,.52,.49,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.35
# Move complete assemblies together; preserve official camera.
for o in list(s.objects):
 if o.type == 'MESH': o.location.x += 1.4
floor.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.018,.013,.011,1)
floor.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.065
top.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.035,.032,.031,1)
s.render.filepath='/app/final.png';s.render.threads_mode='FIXED';s.render.threads=8
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
