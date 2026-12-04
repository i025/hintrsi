import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(4)
def mat(n,c,metal=0,rough=.5):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough;return m
wall=mat('warm pale blush plaster',(.57,.46,.41)); white=mat('white enamel',(.78,.8,.78)); top=mat('charcoal desk laminate',(.075,.073,.069)); chrome=mat('polished steel',(.5,.55,.56),.85,.21); shell=mat('graphite gray molded chair',(.15,.15,.14),0,.4); rubber=mat('caster rubber',(.055,.06,.06),0,.38); floor=mat('dark mirror polished floor',(.065,.052,.046),.35,.085); shade=mat('warm gray fabric shade',(.43,.4,.34))
def cube(n,loc,scale,m,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m)
 if bev: mod=o.modifiers.new('soft edges','BEVEL');mod.width=bev;mod.segments=3;o.modifiers.new('normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,m):
 d=Vector(b)-Vector(a);bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(m);return o
cube('reflective floor',(0,0,-.08),(24,26,.16),floor)
cube('back wall',(0,6,4),(22,.18,8),wall);cube('left wall',(-5.9,-1,4),(.18,14,8),wall)
cube('back skirting',(0,5.87,.15),(12,.08,.22),white);cube('left skirting',(-5.77,-1,.15),(.08,14,.22),white)
cube('left wall cable molding',(-5.74,-1,.32),(.09,14,.045),white)
# tables, three rows of three narrow desks
for y in [-1.65,.65,2.95]:
 for x in [-3.15,0,3.15]:
  cube('thin dark rectangular desktop',(x,y,1.88),(3.06,1.02,.065),top,.012)
  for dx in [-1.36,1.36]:
   for dy in [-.39,.39]: rod('slim white table leg',(x+dx,y+dy,.04),(x+dx,y+dy,1.85),.035,white)
  rod('under desk rail',(x-1.36,y+.38,1.65),(x+1.36,y+.38,1.65),.025,white)
# smooth molded shell, surface grid continuous seat rising into back
 def_unused=0

def chair(x,y,angle=0):
 def tr(p):
  a=angle;return (x+p[0]*math.cos(a)-p[1]*math.sin(a),y+p[0]*math.sin(a)+p[1]*math.cos(a),p[2])
 # chair front points toward +y; back nearest camera
 profile=[(.44,1.02),(.3,1.00),(.06,.99),(-.2,1.03),(-.34,1.15),(-.39,1.43),(-.43,1.73),(-.47,1.88)]
 verts=[];faces=[]
 for j,(yy,z) in enumerate(profile):
  for i in range(13):
   u=(i-6)/6; w=.47 if j<4 else .44-.05*(j/7)**4
   verts.append(tr((u*w,yy+(.055*u*u if j>3 else 0),z+.065*u*u)))
 for j in range(7):
  for i in range(12):
   a=j*13+i;faces.append((a,a+1,a+14,a+13))
 mesh=bpy.data.meshes.new('molded continuous curved shell');mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new('curved gray chair seat and back',mesh);s.collection.objects.link(o);o.data.materials.append(shell)
 sub=o.modifiers.new('rounded shell','SUBSURF');sub.levels=2;sol=o.modifiers.new('shell thickness','SOLIDIFY');sol.thickness=.035
 for p in mesh.polygons:p.use_smooth=True
 rod('gas lift',tr((0,0,.22)),tr((0,0,1.0)),.055,chrome)
 rod('gas lift collar',tr((0,0,.24)),tr((0,0,.56)),.073,chrome)
 for k in range(5):
  a=2*math.pi*k/5; p=(.47*math.cos(a),.47*math.sin(a),.18);rod('five star chrome spoke',tr((0,0,.28)),tr(p),.035,chrome)
  rod('caster fork',tr(p),tr((p[0],p[1],.1)),.025,chrome)
  q=tr((p[0],p[1],.085));bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=1,location=q);o=bpy.context.object;o.name='black rolling caster';o.scale=(.085,.055,.085);o.data.materials.append(rubber)
for x in [-3.15,0,3.15]:
 chair(x,-2.5,0)
 for y in [1.36,3.66]: chair(x,y,math.pi)
# tall white two door cupboards against side/back
for x,y in [(-5.15,1.9),(4.9,4.15)]:
 cube('white storage cabinet',(x,y,.99),(1.02,.52,1.98),white,.018)
 for dx in [-.245,.245]:
  cube('cabinet recessed door',(x+dx,y-.279,1.01),(.465,.045,1.86),white,.009)
  cube('door upper inset',(x+dx,y-.307,1.08),(.37,.015,1.64),white,.005)
  rod('cabinet handle',(x+dx+(.14 if dx<0 else -.14),y-.34,.85),(x+dx+(.14 if dx<0 else -.14),y-.34,1.02),.015,white)
for x,y in [(-4.65,3.45),(5.9,4.65)]:
 rod('lamp slender pole',(x,y,.06),(x,y,2.95),.024,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.26,depth=.045,location=(x,y,.035));bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.29,radius2=.18,depth=.46,location=(x,y,2.85));bpy.context.object.name='tapered fabric floor lampshade';bpy.context.object.data.materials.append(shade)
# Move the complete furniture assemblies forward to match reference framing.
for obj in list(s.objects):
 if obj.type == 'MESH' and obj.name not in ['reflective floor','back wall','left wall','back skirting','left skirting','left wall cable molding']:
  obj.location.y -= 1.5
# Align room corner and furniture horizontally with the reference.
for obj in list(s.objects):
 if obj.type == 'MESH' and obj.name != 'reflective floor':
  obj.location.x += 1.6 if obj.name not in ['left wall','left skirting','left wall cable molding'] else 2.0
# broad soft illumination
s.world.color=(.23,.23,.23)
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('large soft ceiling light',(0,-1,7),1700,7,(0,1,0));area('front window softbox',(-3,-6,5),1000,5,(0,2,1))
s.cycles.samples=40;s.cycles.use_denoising=True;s.render.threads_mode='FIXED';s.render.threads=8
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
