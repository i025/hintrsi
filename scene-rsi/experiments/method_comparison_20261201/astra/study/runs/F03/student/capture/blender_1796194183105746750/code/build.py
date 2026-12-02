import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm blush plaster',(.57,.45,.40),.83)
floor=mat('Polished dark brown floor',(.075,.060,.052),.13)
white=mat('Warm white enamel',(.72,.72,.68),.32)
top=mat('Charcoal desktop',(.075,.072,.069),.48)
chairmat=mat('Graphite molded chair',(.105,.102,.095),.46)
chrome=mat('Chrome chair bases',(.48,.51,.52),.22,.85)
wheel=mat('Caster rubber',(.048,.051,.050),.65)
shade=mat('Linen lampshades',(.48,.44,.36),.85)
def cube(n,loc,scale,m,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(m)
 if bevel: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,m):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(m); return o
cube('Reflective floor',(0,0,-.08),(24,26,.16),floor)
cube('Back wall',(0,6.2,4.5),(22,.16,9),wall)
cube('Left wall',(-5.3,0,4.5),(.16,16,9),wall)
cube('Left skirting',(-5.19,0,.13),(.075,16,.25),white)
cube('Back skirting',(0,6.09,.13),(22,.075,.25),white)
def desk(x,y):
 cube('Thin dark rectangular desktop',(x,y,1.55),(2.85,1.03,.065),top,.008)
 for dx in [-1.29,1.29]:
  for dy in [-.40,.40]: rod('Slim white desk leg',(x+dx,y+dy,.04),(x+dx,y+dy,1.52),.032,white)
 for dx in [-1.29,1.29]: cube('Desk side apron',(x+dx,y,1.39),(.045,.85,.10),white)
def chair(x,y,ang=0):
 def pt(a,b,z): return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 # curved shell from seat front through back, with rounded corners via subdivision
 verts=[]; faces=[]
 profiles=[(-.43,.89,.38),(-.38,.88,.48),(-.10,.86,.49),(.23,.91,.48),(.34,1.03,.46),(.39,1.35,.44),(.42,1.66,.39),(.40,1.72,.32)]
 for b,z,w in profiles:
  for t in [-1,-.9,-.55,0,.55,.9,1]: verts.append(pt(t*w,b+.055*t*t,z+.035*t*t))
 for j in range(len(profiles)-1):
  for i in range(6): a=j*7+i; faces.append((a,a+1,a+8,a+7))
 mesh=bpy.data.meshes.new('Chair shell mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('Sculpted armless chair shell',mesh); s.collection.objects.link(o); o.data.materials.append(chairmat)
 mod=o.modifiers.new('Smooth molded curvature','SUBSURF'); mod.levels=2; mod=o.modifiers.new('Shell thickness','SOLIDIFY'); mod.thickness=.035
 for p in mesh.polygons:p.use_smooth=True
 rod('Seat piston',pt(0,0,.21),pt(0,0,.86),.046,chrome)
 for i in range(5):
  a=i*2*math.pi/5; u=.44*math.cos(a); v=.44*math.sin(a)
  rod('Five star base arm',pt(0,0,.23),pt(u,v,.17),.035,chrome)
  rod('Caster pin',pt(u,v,.09),pt(u,v,.18),.025,chrome)
  pos=pt(u,v,.085); bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=1,location=pos); o=bpy.context.object; o.name='Black caster'; o.scale=(.075,.045,.075); o.data.materials.append(wheel)
for y in [-2.0,.55,3.05]:
 for x in [-3.1,-.15,2.8]:
  desk(x,y)
  chair(x,y+ .83,math.pi)
# nearer chairs with backs toward the viewer
for x,a in [(-3.6,-.6),(-.5,.15),(3.2,.10)]: chair(x,-3.15,a+math.pi)
def cabinet(x,y):
 cube('White storage cabinet',(x,y,.92),(.95,.43,1.84),white,.015)
 for dx in [-.23,.23]:
  cube('Cabinet inset door',(x+dx,y-.228,.93),(.44,.025,1.72),white,.009)
  cube('Door recessed panel',(x+dx,y-.245,.95),(.35,.009,1.52),white,.006)
cabinet(-4.65,1.6); cabinet(4.15,4.1)
def lamp(x,y):
 rod('Lamp tall stem',(x,y,.07),(x,y,2.65),.025,chrome)
 rod('Lamp round base',(x,y,.025),(x,y,.065),.23,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.32,radius2=.22,depth=.52,location=(x,y,2.73)); o=bpy.context.object; o.name='Tapered linen floor lamp shade'; o.data.materials.append(shade)
lamp(-4.65,3.15); lamp(5.1,4.4)
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.name=n; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
# Shift the room and furnishings into the reference framing without changing the camera.
for obj in list(s.objects):
 if obj.type == 'MESH': obj.location.x += 1.65
floor.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.018,.012,.009,1)
floor.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.065
area('Large soft room light',(-1,-2,7),1200,7,(0,1,0))
area('Front daylight',(1,-7,5),450,5,(0,2,1))
s.world.color=(.25,.25,.25)
s.render.filepath='/app/final.png'; s.render.threads_mode='FIXED'; s.render.threads=8
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend'); bpy.ops.render.render(write_still=True)
