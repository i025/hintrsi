import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,m=0):
 a=bpy.data.materials.new(n); a.diffuse_color=(*c,1); a.use_nodes=True
 p=a.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=m
 return a
wall=mat('Warm plaster',(.56,.44,.39),.85); white=mat('White painted trim',(.8,.81,.79),.4)
top=mat('Charcoal desktops',(.045,.043,.041),.38); chairmat=mat('Gray molded chair shell',(.19,.185,.17),.45)
metal=mat('Brushed chrome',(.55,.58,.59),.23,.8); legs=mat('Light gray table legs',(.64,.65,.63),.3,.35)
black=mat('Caster rubber',(.045,.05,.05),.32); floor=mat('Polished dark floor',(.022,.018,.017),.105,.25); shade=mat('Warm linen shade',(.5,.46,.38),.75)
def box(n,loc,dim,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel:
  mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
box('Floor',(0,0,-.06),(22,25,.12),floor)
box('Back wall',(0,5,4),(20,.15,8),wall); box('Left wall',(-5.4,-1,4),(.15,12,8),wall)
box('Back skirting',(0,4.88,.13),(20,.08,.26),white); box('Left skirting',(-5.29,-1,.13),(.08,12,.26),white)
# Table assemblies
for row,y in enumerate([-2.6,-.65,1.8]):
 for col,x in enumerate([-2.1,.7,3.5]):
  box('Desktop %s %s'%(row,col),(x,y,1.48),(2.72,1.02,.065),top,.012)
  for dx in [-1.23,1.23]:
   for dy in [-.39,.39]:rod('Table leg',(x+dx,y+dy,.02),(x+dx,y+dy,1.45),.027,legs)
# Curved continuous seat and back: local front points toward +Y

def chair(x,y,ang):
 def pt(p):
  a=math.radians(ang); return (x+p[0]*math.cos(a)-p[1]*math.sin(a),y+p[0]*math.sin(a)+p[1]*math.cos(a),p[2])
 # shell cross-section from front lip through seat to curved back
 profile=[(.39,.86),(.31,.83),(.05,.81),(-.24,.84),(-.36,.94),(-.40,1.15),(-.44,1.43),(-.47,1.61),(-.45,1.66)]
 verts=[]; faces=[]; N=16
 for j,(yy,z) in enumerate(profile):
  width=.43 if j<5 else .40
  if j==8:width=.32
  for i in range(N+1):
   u=-1+2*i/N; zz=z+.065*u*u if j<5 else z-.045*u*u
   verts.append(pt((u*width,yy+(.065*u*u if j>=4 else 0),zz)))
 for j in range(len(profile)-1):
  for i in range(N):
   k=j*(N+1)+i; faces.append((k,k+1,k+N+2,k+N+1))
 mesh=bpy.data.meshes.new('Sculpted chair mesh');mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new('Continuous molded seat and back',mesh);s.collection.objects.link(o);o.data.materials.append(chairmat)
 sub=o.modifiers.new('Smooth shell','SUBSURF');sub.levels=2
 sol=o.modifiers.new('Shell thickness','SOLIDIFY');sol.thickness=.035
 for p in mesh.polygons:p.use_smooth=True
 rod('Seat mounting post',pt((0,0,.2)),pt((0,0,.83)),.047,metal)
 box('Seat mount',pt((0,0,.78)),(.28,.24,.06),black,.02)
 for i in range(5):
  a=i*2*math.pi/5; dx=.43*math.cos(a);dy=.43*math.sin(a)
  rod('Five star spoke',pt((0,0,.22)),pt((dx,dy,.16)),.027,metal)
  rod('Caster pin',pt((dx,dy,.1)),pt((dx,dy,.18)),.022,metal)
  o=rod('Caster wheel',pt((dx-.035,dy,.075)),pt((dx+.035,dy,.075)),.075,black)
for row,y in enumerate([-2.6,-.65,1.8]):
 for col,x in enumerate([-2.1,.7,3.5]):
  chair(x,y-.84 if row==0 else y+.70,55 if row==0 and col==0 else (8 if row==0 else 180))
# Peripheral storage
for x,y in [(-4.37,.3),(2.65,1.5)]:
 box('White cabinet carcass',(x,y,.94),(.85,.53,1.88),white,.018)
 for dx in [-.205,.205]:
  box('Cabinet door',(x+dx,y-.281,.96),(.385,.035,1.77),white,.008)
  box('Recessed door panel',(x+dx,y-.304,.99),(.30,.012,1.52),white,.006)
for x,y in [(-3.90,1.35),(3.45,1.7)]:
 rod('Lamp standard',(x,y,.08),(x,y,2.65),.024,metal)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.24,depth=.05,location=(x,y,.035));bpy.context.object.data.materials.append(metal)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.30,radius2=.19,depth=.49,location=(x,y,2.65));bpy.context.object.name='Tapered linen lamp shade';bpy.context.object.data.materials.append(shade)
# Reposition the modeled room without changing the official camera.
for obj in list(s.objects):
 if obj.type == 'MESH' and obj.name not in ['Floor','Back wall','Back skirting']:
  obj.location.x += 1.5
# Soft room illumination
s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.64,.60,.56,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.35
for name,loc,power,size in [('Large softbox',(-3,-4,6),1100,5),('Ceiling fill',(3,1,6),700,4)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector((0,0,0))-o.location).to_track_quat('-Z','Y').to_euler()
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
