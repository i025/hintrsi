import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,metal=0,rough=.4):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough; return m
wall=mat('Warm plaster',(.61,.48,.42),0,.85); white=mat('Ivory painted trim',(.8,.81,.79)); top=mat('Charcoal laminate',(.045,.043,.041),0,.65); chrome=mat('Brushed chrome',(.52,.55,.56),.78,.22); shell=mat('Warm gray chair shell',(.095,.092,.085),0,.48); rubber=mat('Caster rubber',(.065,.069,.068),0,.5); floor=mat('Polished dark floor',(.022,.016,.013),.2,.075); shade=mat('Linen shades',(.55,.51,.43),0,.9)
def cube(n,loc,sc,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=sc; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bev; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('Floor',(0,0,-.09),(25,26,.18),floor)
cube('Rear wall',(0,5.5,3.5),(20,.18,7),wall)
cube('Left wall',(-4.2,-1,3.5),(.18,13,7),wall)
cube('Rear baseboard',(0,5.36,.16),(11.2,.12,.25),white,.015)
cube('Left baseboard',(-4.06,-1,.16),(.12,13,.25),white,.015)
def table(x,y):
 cube('Thin dark tabletop',(x,y,1.47),(2.85,1.05,.065),top,.012)
 for dx in [-1.31,1.31]:
  for dy in [-.41,.41]:rod('Slender table leg',(x+dx,y+dy,.035),(x+dx,y+dy,1.43),.027,white)
 rod('Under top frame',(x-1.32,y+.37,1.36),(x+1.32,y+.37,1.36),.025,chrome)
def chair(x,y,ang=0):
 def pt(a,b,z):return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 # curved shell: seat flowing into back, with rounded lateral profile
 verts=[]; faces=[]
 profile=[(.37,.83),(.20,.79),(-.12,.79),(-.36,.84),(-.47,.99),(-.50,1.24),(-.47,1.56),(-.43,1.66)]
 for j,(yy,z) in enumerate(profile):
  w=.39 if j<5 else .36
  if j==7:w=.29
  for i in range(13):
   u=-1+2*i/12; verts.append(pt(w*u,yy+.045*u*u,z+.045*u*u))
 for j in range(len(profile)-1):
  for i in range(12):a=j*13+i; faces.append((a,a+1,a+14,a+13))
 me=bpy.data.meshes.new('Continuous curved shell'); me.from_pydata(verts,[],faces); me.update(); o=bpy.data.objects.new('Molded chair seat and back',me); s.collection.objects.link(o); o.data.materials.append(shell)
 mod=o.modifiers.new('Smooth shell','SUBSURF'); mod.levels=2; mod=o.modifiers.new('Shell thickness','SOLIDIFY'); mod.thickness=.035
 for p in me.polygons:p.use_smooth=True
 rod('Chair gas lift',pt(0,0,.19),pt(0,0,.79),.043,chrome)
 for k in range(5):
  t=k*2*math.pi/5; a=.39*math.cos(t); b=.39*math.sin(t)
  rod('Radial chrome spoke',pt(0,0,.23),pt(a,b,.17),.027,chrome)
  rod('Caster fork',pt(a,b,.17),pt(a,b,.09),.021,chrome)
  o=rod('Small caster',pt(a-.035,b,.075),pt(a+.035,b,.075),.065,rubber)
for y in [-3.05,.15,2.85]:
 for x in [-1.95,.98,3.91]:table(x,y)
for row,y in enumerate([-3.85,-.65,2.05]):
 for col,x in enumerate([-1.95,.98,3.91]):chair(x,y,-.35 if row==0 and col==0 else 0)
def cabinet(x,y):
 cube('Tall pale storage cabinet',(x,y,.95),(1.05,.46,1.9),white,.025)
 for dx in [-.255,.255]:
  cube('Inset cabinet door',(x+dx,y-.25,.98),(.47,.035,1.73),white,.018)
  rod('Door handle',(x+dx+(.14 if dx<0 else -.14),y-.285,.91),(x+dx+(.14 if dx<0 else -.14),y-.285,1.07),.012,chrome)
def lamp(x,y):
 rod('Lamp stem',(x,y,.05),(x,y,2.35),.021,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=.23,depth=.045,location=(x,y,.035)); bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.29,radius2=.18,depth=.44,location=(x,y,2.37)); bpy.context.object.name='Tapered linen lampshade'; bpy.context.object.data.materials.append(shade)
cabinet(-3.0,1.25); lamp(-3.25,1.85); cabinet(4.75,3.0); lamp(5.2,2.6)
s.world.use_nodes=True; s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.68,.64,.60,1); s.world.node_tree.nodes.get('Background').inputs[1].default_value=.45
def area(n,loc,energy,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.name=n; o.data.energy=energy; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft ceiling light',(0,-1,6),1500,7,(0,1,0)); area('Front daylight',(-3,-6,4.8),850,5,(0,1,1))
s.render.threads_mode='FIXED'; s.render.threads=8; s.cycles.samples=48
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend'); bpy.ops.render.render(write_still=True)
