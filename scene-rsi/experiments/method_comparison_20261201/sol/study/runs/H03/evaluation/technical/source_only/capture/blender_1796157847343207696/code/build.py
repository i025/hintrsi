import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,m=0):
 a=bpy.data.materials.new(n); a.diffuse_color=(*c,1); a.use_nodes=True; p=a.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=m; return a
wall=mat('Warm plaster',(.57,.46,.41),.85); floor=mat('Polished dark brown floor',(.025,.018,.014),.075); top=mat('Charcoal desktops',(.035,.033,.030),.48); steel=mat('Brushed chrome',(.48,.50,.49),.24,.8); white=mat('Ivory painted metal',(.72,.73,.70),.45); shell=mat('Warm grey chair shells',(.085,.080,.070),.45); rubber=mat('Caster rubber',(.055,.055,.05),.55); shade=mat('Linen lampshades',(.46,.43,.36),.8)
def cube(n,loc,dim,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bev; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('Floor',(0,0,-.08),(30,30,.16),floor)
cube('Back wall',(0,5.4,3.5),(20,.15,7),wall); cube('Left wall',(-5.4,0,3.5),(.15,20,7),wall)
cube('Left skirting',(-5.29,0,.23),(.09,20,.20),white);cube('Rear skirting',(0,5.29,.23),(20,.09,.20),white)
for y in [-1.4,.8,3.0]:
 for x in [-3,0,3]:
  cube('Thin rectangular desktop',(x,y,1.48),(2.94,1.02,.065),top,.012)
  for dx in [-1.32,1.32]:
   for dy in [-.39,.39]:rod('Slender desk leg',(x+dx,y+dy,.035),(x+dx,y+dy,1.45),.027,white)
  rod('Under tabletop rail',(x-1.32,y+.36,1.35),(x+1.32,y+.36,1.35),.027,steel)

def chair(x,y,ang):
 def tr(p):
  a=math.radians(ang);return (x+p[0]*math.cos(a)-p[1]*math.sin(a),y+p[0]*math.sin(a)+p[1]*math.cos(a),p[2])
 # continuous molded shell, seat to curved back, rounded width profile
 verts=[]; faces=[]; sections=[(-.42,.87,.35),(-.25,.83,.46),(.05,.83,.48),(.29,.88,.45),(.38,1.05,.43),(.40,1.36,.40),(.37,1.68,.34)]
 for yy,z,w in sections:
  for i in range(13):
   u=-1+2*i/12; verts.append(tr((u*w,yy+.07*u*u,z+.055*u*u)))
 for j in range(len(sections)-1):
  for i in range(12):a=j*13+i;faces.append((a,a+1,a+14,a+13))
 me=bpy.data.meshes.new('Molded shell');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('Sculpted armless chair',me);s.collection.objects.link(o);o.data.materials.append(shell)
 mod=o.modifiers.new('Rounded shell','SUBSURF');mod.levels=2;mod=o.modifiers.new('Shell thickness','SOLIDIFY');mod.thickness=.032
 for p in me.polygons:p.use_smooth=True
 rod('Gas lift',tr((0,0,.18)),tr((0,0,.83)),.046,steel)
 for i in range(5):
  a=i*math.tau/5; xx=.44*math.cos(a); yy=.44*math.sin(a)
  rod('Five star spoke',tr((0,0,.24)),tr((xx,yy,.16)),.035,steel)
  rod('Caster axle',tr((xx-.055,yy,.09)),tr((xx+.055,yy,.09)),.075,rubber)
for y in [-2.25,-.05,2.15]:
 for x in [-3,0,3]:chair(x,y,165 if y==-2.25 else 0)
for x in [-4.6,4.35]:
 cube('Tall white cabinet',(x,3.5,1.12),(1,.48,2.24),white,.015)
 for dx in [-.235,.235]:
  cube('Recessed cabinet door',(x+dx,3.245,1.15),(.43,.035,2.06),white,.012)
for x,y in [(-4.6,4.4),(4.9,4.4)]:
 rod('Lamp stem',(x,y,.06),(x,y,2.68),.023,steel)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.30,radius2=.20,depth=.45,location=(x,y,2.75));bpy.context.object.name='Tapered linen lamp shade';bpy.context.object.data.materials.append(shade)
 rod('Lamp base',(x,y,.025),(x,y,.065),.21,steel)
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft ceiling illumination',(0,-1,6),1300,7,(0,1,0));area('Front window soft light',(-3,-5,4.5),850,5,(0,2,1))
s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.45,.42,.39,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.35
# Bounded layout revision: shift furniture right; enlarge the near row by depth only.
for o in list(s.objects):
 if o.type == 'MESH' and o.name not in ['Floor','Back wall','Left wall','Left skirting','Rear skirting']:
  if any(o.name.startswith(n) for n in ['Tall white cabinet','Recessed cabinet door','Lamp stem','Lamp base','Tapered linen lamp shade']): continue
  o.location.x += .8
  # Chair shells store world-space vertices; translate their complete geometry coherently.
  if o.name.startswith('Sculpted armless chair'):
   cy=sum(v.co.y for v in o.data.vertices)/len(o.data.vertices)
   o.location.y -= .9 if cy < -1.5 else .25
  else:
   o.location.y -= .9 if o.location.y < -1.0 else .25
s.render.filepath='/app/final.png';s.render.threads_mode='FIXED';s.render.threads=8
s.cycles.samples=32
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
