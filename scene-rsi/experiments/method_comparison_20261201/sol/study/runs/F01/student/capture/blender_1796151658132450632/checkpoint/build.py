import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
# All geometry is authored here; the initialized camera and color pipeline remain untouched.
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm blush plaster',(.57,.45,.40),.85)
white=mat('ivory painted trim and table legs',(.78,.79,.76),.32)
top=mat('charcoal laminate',(.075,.075,.071),.52)
chairmat=mat('warm gray molded polypropylene',(.14,.145,.135),.43)
chrome=mat('polished aluminum',(.45,.49,.49),.21,.85)
rubber=mat('gray caster rubber',(.11,.125,.12),.4)
floor=mat('black polished floor',(.026,.022,.021),.095,.25)
shade=mat('linen shades',(.52,.48,.39),.85)
def cube(n,loc,scale,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('soft edges','BEVEL');mod.width=bev;mod.segments=3;o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 a,b=Vector(a),Vector(b); d=b-a; bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=d.length,location=(a+b)/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('reflective floor',(0,0,-.065),(24,24,.12),floor)
cube('back plaster wall',(0,5.1,3.8),(18,.16,7.6),wall)
cube('left plaster wall',(-4.65,0,3.8),(.16,10.2,7.6),wall)
cube('back baseboard',(0,4.99,.16),(18,.055,.27),white)
cube('left baseboard',(-4.54,0,.16),(.055,10.2,.27),white)
cube('left wall horizontal trim',(-4.54,0,.31),(.065,10.2,.055),white)
# nine simple individual rectangular tables
for row,y in enumerate([-2.4,.30,3.01]):
 for col,x in enumerate([-2.85,-.35,2.15]):
  cube('desk top %s %s'%(row,col),(x,y,1.48),(2.43,.91,.065),top,.012)
  for dx in [-1.13,1.13]:
   for dy in [-.36,.36]:rod('slender ivory desk leg',(x+dx,y+dy,.025),(x+dx,y+dy,1.45),.028,white)
# chair shell: continuous curved seat rising into back; locally front is +Y
# ring sections define rear back through bucket and forward seat lip
def chair(x,y,angle=0):
 def tr(p):
  a=angle;return (x+p[0]*math.cos(a)-p[1]*math.sin(a),y+p[0]*math.sin(a)+p[1]*math.cos(a),p[2])
 sections=[(-.32,1.36,.255),(-.37,1.32,.30),(-.385,1.16,.32),(-.36,.94,.32),(-.30,.80,.325),(-.15,.745,.34),(.08,.745,.34),(.28,.77,.32),(.34,.79,.29)]
 verts=[]; faces=[];N=16
 for yy,z,w in sections:
  for j in range(N+1):
   t=-1+2*j/N; verts.append(tr((t*w,yy,z+.045*t*t)))
 for i in range(len(sections)-1):
  for j in range(N):a=i*(N+1)+j;faces.append((a,a+1,a+N+2,a+N+1))
 me=bpy.data.meshes.new('molded shell mesh');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('continuous curved chair shell',me);s.collection.objects.link(o);o.data.materials.append(chairmat)
 for p in me.polygons:p.use_smooth=True
 mod=o.modifiers.new('smooth molding','SUBSURF');mod.levels=2
 mod=o.modifiers.new('shell thickness','SOLIDIFY');mod.thickness=.022
 rod('seat piston',tr((0,0,.17)),tr((0,0,.73)),.045,chrome)
 cube('seat underside',tr((0,0,.71)),(.35,.29,.055),chairmat,.025)
 for j in range(5):
  a=j*math.tau/5+.2;ex=.40*math.cos(a);ey=.40*math.sin(a)
  rod('five star aluminum base',tr((0,0,.22)),tr((ex,ey,.14)),.032,chrome)
  rod('caster fork',tr((ex,ey,.07)),tr((ex,ey,.17)),.023,chrome)
  # caster axle parallel local X
  ob=rod('caster wheel',tr((ex-.028,ey,.067)),tr((ex+.028,ey,.067)),.065,rubber)
for y in [-3.09,-.39,2.32]:
 for x in [-2.85,-.35,2.15]:chair(x,y)
# cabinets at the two ends of the rear wall
for x in [-3.93,3.95]:
 cube('white storage cabinet',(x,3.30,.86),(.91,.50,1.72),white,.014)
 for dx in [-.225,.225]:
  cube('inset cabinet door',(x+dx,3.035,.87),(.43,.035,1.63),white,.013)
  cube('raised door panel',(x+dx,3.01,.87),(.34,.019,1.47),white,.008)
  rod('small cabinet handle',(x+dx+(-.14 if dx>0 else .14),2.982,.77),(x+dx+(-.14 if dx>0 else .14),2.982,.96),.009,chrome)
for x in [-3.66,4.66]:
 y=3.9
 rod('floor lamp stem',(x,y,.04),(x,y,2.35),.018,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.19,depth=.035,location=(x,y,.025));bpy.context.object.data.materials.append(chrome);bpy.context.object.name='lamp base'
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.25,radius2=.16,depth=.43,end_fill_type='NOTHING',location=(x,y,2.29));o=bpy.context.object;o.name='tapered fabric lampshade';o.data.materials.append(shade);mod=o.modifiers.new('fabric thickness','SOLIDIFY');mod.thickness=.009
# Bring the side storage and lamps forward to flank the expanded seating.
for o in list(s.objects):
 if any(k in o.name for k in ['storage cabinet','cabinet door','door panel','cabinet handle','floor lamp','lamp base','lampshade']):
  o.location.y -= 1.6
# Shift the furniture ensemble right within the fixed official view.
for o in list(s.objects):
 if o.type == 'MESH' and not any(k in o.name for k in ['reflective floor','plaster wall','baseboard','horizontal trim']):
  o.location.x += 1.05
# soft diffuse room illumination
s.world.color=(.3,.3,.3)
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('large ceiling softbox',(0,-.4,6.4),1200,7,(0,1,0))
area('front window soft fill',(0,-6,4.5),700,5,(0,2,1))
s.render.threads_mode='FIXED';s.render.threads=8
s.cycles.samples=48
s.cycles.use_denoising=True
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
