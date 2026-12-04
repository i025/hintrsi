import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
for o in list(bpy.data.objects):
 if o != s.camera: bpy.data.objects.remove(o,do_unlink=True)
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm plaster',(0.65,.54,.51)); floor=mat('dark polished floor',(.075,.055,.05),.16); top=mat('charcoal table top',(.105,.10,.10),.5); chairmat=mat('charcoal chair shell',(.16,.16,.16),.36); metal=mat('satin metal',(.45,.47,.46),.28,.72); white=mat('cabinet white',(.8,.8,.78)); trim=mat('white baseboards',(.85,.84,.81)); shade=mat('linen shades',(.48,.44,.39)); black=mat('casters',(.055,.055,.055))
def cube(n,loc,dim,m,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(m)
 if bevel: mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,m):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(m); return o
def ball(n,loc,scale,m):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=12,location=loc); o=bpy.context.object; o.name=n; o.scale=scale; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o
cube('floor',(0,0,-.09),(18,18,.18),floor)
cube('back wall',(0,5,2.4),(18,.12,4.8),wall); cube('left wall',(-5,0,2.4),(.12,18,4.8),wall)
cube('back baseboard',(0,4.91,.12),(18,.08,.24),trim,.012); cube('left baseboard',(-4.91,0,.12),(.08,10,.24),trim,.012)
def table(x,y,w=2.15):
 cube('table top',(x,y,.76),(w,.72,.065),top,.012)
 for dx in [-w/2+.10,w/2-.10]:
  for dy in [-.27,.27]: cyl('table leg',(x+dx,y+dy,.05),(x+dx,y+dy,.73),.023,metal)
def chair(x,y,ang=0):
 def pt(a,b,z): return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 ball('curved seat',pt(0,0,.48),(.37,.31,.075),chairmat)
 o=ball('rounded back',pt(0,.24,.77),(.35,.085,.38),chairmat); o.rotation_euler[2]=ang
 cyl('chair stem',pt(0,0,.12),pt(0,0,.47),.035,metal)
 for i in range(5):
  a=i*2*math.pi/5; end=(.38*math.cos(a),.38*math.sin(a)); cyl('chair spoke',pt(0,0,.15),pt(*end,.10),.025,metal); ball('caster',pt(*end,.07),(.065,.045,.06),black)
for y in [3.65,2.45,1.20]:
 for x in [-3.2,-.9,1.4]: table(x,y,2.2)
 for x in [-3.2,-.9,1.4]: chair(x,y-.55)
for x in [-3.25,-.9,1.45]: table(x,-.20,2.25)
for x in [-3.2,-.9,1.5]: chair(x,-.80,0 if x!=-3.2 else -.8)
for x in [-4.35,3.0]:
 cube('white cabinet',(x,4.25,.57),(.58,.42,1.14),white,.015)
 cube('cabinet door',(x,4.02,.59),(.50,.025,1.02),trim,.006)
for x in [-4.2,3.65]:
 cyl('lamp pole',(x,4.0,.06),(x,4.0,1.72),.022,metal)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.25,radius2=.14,depth=.42,location=(x,4,1.85)); bpy.context.object.name='tapered lampshade'; bpy.context.object.data.materials.append(shade)
def light(loc,power,size):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector((0,1,0))-o.location).to_track_quat('-Z','Y').to_euler()
light((0,-2,5.5),800,6); light((-3,1,4.4),400,4)
# Bring the furniture group forward to match the foreground cropping.
for obj in bpy.data.objects:
 if obj.name.startswith(('table','chair','curved seat','rounded back','caster')):
  obj.location.y -= 2.2
# Extend the walls beyond the camera frame.
for obj in bpy.data.objects:
 if obj.name.startswith(('back wall','left wall')):
  obj.scale.z = 2
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
