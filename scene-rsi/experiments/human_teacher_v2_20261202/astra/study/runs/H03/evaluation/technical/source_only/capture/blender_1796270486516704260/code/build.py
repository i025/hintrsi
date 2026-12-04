import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=metal
 return m
wall=mat('Warm plaster',(.57,.46,.41)); white=mat('Ivory painted trim',(.8,.81,.79)); top=mat('Charcoal desktop',(.065,.063,.061),.43); shell=mat('Warm gray molded shell',(.18,.175,.16),.35); steel=mat('Polished metal',(.55,.58,.59),.22,.8); rubber=mat('Caster tires',(.065,.07,.07),.38); floor=mat('Glossy dark floor',(.035,.026,.023),.095); shade=mat('Linen shades',(.52,.48,.40),.72)
def box(n,loc,scale,m,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(m)
 if bev: q=o.modifiers.new('Soft edges','BEVEL'); q.width=bev; q.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,m):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(m)
 for p in o.data.polygons:p.use_smooth=True
 return o
box('Floor',(0,1,-.08),(22,24,.16),floor)
box('Back wall',(0,6,4),(20,.16,8),wall)
box('Left wall',(-5.3,0,4),(.16,12,8),wall)
box('Back skirting',(0,5.88,.13),(10.6,.06,.26),white)
box('Left skirting',(-5.18,0,.13),(.06,12,.26),white)
for x in range(-10,11): box('Floor seam',(x,0,.001),(.006,24,.002),floor)
for y in range(-10,13,2): box('Floor seam',(0,y,.001),(22,.006,.002),floor)
def desk(x,y):
 box('Thin charcoal tabletop',(x,y,1.53),(2.65,.94,.075),top,.012)
 for dx in [-1.2,1.2]:
  for dy in [-.36,.36]: rod('Slim pale desk leg',(x+dx,y+dy,.03),(x+dx,y+dy,1.5),.027,white)
 for dx in [-1.2,1.2]: box('Underframe',(x+dx,y,1.43),(.035,.8,.07),steel)
def chair(x,y,ang):
 def tr(p):
  a,b,z=p; return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 # Continuous seat flowing into the curved back; front is local negative Y.
 path=[(-.43,.88,.34),(-.38,.86,.43),(-.16,.84,.46),(.10,.86,.46),(.28,.94,.46),(.34,1.20,.46),(.39,1.52,.45),(.40,1.72,.42),(.40,1.76,.37)]
 verts=[]; faces=[]; N=12
 for j,(yy,z,w) in enumerate(path):
  for i in range(N+1):
   u=2*i/N-1; verts.append(tr((u*w,yy+(.035*u*u if j>3 else 0),z+(.065*u*u if j<5 else -.075*u*u))))
 for j in range(len(path)-1):
  for i in range(N):
   k=j*(N+1)+i; faces.append((k,k+1,k+N+2,k+N+1))
 me=bpy.data.meshes.new('Shell mesh'); me.from_pydata(verts,[],faces); me.update(); o=bpy.data.objects.new('Continuous curved chair shell',me); s.collection.objects.link(o); o.data.materials.append(shell)
 sub=o.modifiers.new('Rounded molded form','SUBSURF'); sub.levels=2
 sol=o.modifiers.new('Shell thickness','SOLIDIFY'); sol.thickness=.025
 for p in me.polygons:p.use_smooth=True
 rod('Chair central gas lift',tr((0,0,.19)),tr((0,0,.83)),.045,steel)
 for k in range(5):
  a=k*math.tau/5; dx=.43*math.cos(a); dy=.43*math.sin(a)
  rod('Radiating chrome spoke',tr((0,0,.22)),tr((dx,dy,.15)),.027,steel)
  rod('Caster fork',tr((dx,dy,.08)),tr((dx,dy,.17)),.025,steel)
  rod('Wheel',tr((dx-.045,dy,.075)),tr((dx+.045,dy,.075)),.071,rubber)
for y in [3.65,1.55,-.65]:
 for x in [-2.9,-.12,2.66]: desk(x,y)
for y in [4.25,2.15]:
 for x in [-2.9,-.12,2.66]: chair(x,y,math.pi)
chair(-3.15,-1.38,2.2)
chair(-.85,-1.65,math.pi-.25)
chair(2.55,-2.25,math.pi+.12)
chair(-.12,-.05,math.pi)
chair(2.66,-.05,math.pi)
def cabinet(x,y):
 box('White side cabinet',(x,y,.94),(.95,.53,1.88),white,.014)
 for dx in [-.225,.225]:
  box('Recessed cabinet door',(x+dx,y-.282,.96),(.425,.035,1.71),white,.008)
  box('Inset panel',(x+dx,y-.306,.96),(.34,.012,1.55),white,.005)
  box('Door pull',(x+dx+(.12 if dx<0 else -.12),y-.33,1.02),(.025,.035,.12),steel,.005)
def lamp(x,y):
 rod('Lamp stem',(x,y,.08),(x,y,2.55),.022,steel)
 rod('Lamp foot',(x,y,.035),(x,y,.07),.22,steel)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.29,radius2=.19,depth=.48,location=(x,y,2.64)); bpy.context.object.name='Tapered fabric lampshade'; bpy.context.object.data.materials.append(shade)
cabinet(-4.55,2.45); lamp(-4.08,3.1)
cabinet(4.0,4.7); lamp(4.85,5.0)
# Bring the furniture into the foreground while retaining the official view.
room_prefixes=('Floor','Back wall','Left wall','Back skirting','Left skirting')
for obj in list(s.objects):
 if obj.type=='MESH' and not obj.name.startswith(room_prefixes):
  obj.location.x=obj.location.x*1.12+.8
  obj.location.y=obj.location.y*1.12-1.0
  # Shell vertices are authored in world coordinates.
  if obj.name.startswith('Continuous curved chair shell'):
   for v in obj.data.vertices:
    v.co.x*=1.12; v.co.y*=1.12
  else:
   obj.scale.x*=1.12; obj.scale.y*=1.12

def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.name=n; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft window',(-3,-4,6.5),950,5,(0,1,0))
area('Ceiling soft fill',(3,2,6),700,4,(0,1,0))
s.world.use_nodes=True; s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.55,.5,.46,1); s.world.node_tree.nodes.get('Background').inputs[1].default_value=.35
s.render.filepath='/app/final.png'; s.render.threads_mode='FIXED'; s.render.threads=8
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend'); bpy.ops.render.render(write_still=True)
