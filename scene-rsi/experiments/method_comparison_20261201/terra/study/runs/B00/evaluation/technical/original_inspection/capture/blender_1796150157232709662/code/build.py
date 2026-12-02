import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(4)
# materials
def mat(name, color, rough=.5, metal=0):
 m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*color,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal
 return m
wall=mat('warm pale blush plaster',(.65,.52,.49),.85); floor=mat('dark glossy brown floor',(.055,.033,.029),.10); white=mat('painted white',(.8,.8,.78),.45); top=mat('charcoal laminate',(.105,.10,.10),.63); edge=mat('dark table edges',(.055,.052,.05),.5); steel=mat('brushed steel',(.44,.46,.45),.28,.75); black=mat('black plastic chair',(.075,.073,.073),.55); rubber=mat('caster rubber',(.055,.06,.06),.6); shade=mat('warm linen lamp shades',(.48,.43,.37),.85)
def cube(name, loc, scale, material, bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=name; o.dimensions=scale; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); o.data.materials.append(material)
 if bevel:
  mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bevel; mod.segments=2; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(name, a, b, r, material, vertices=16):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2
 bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=r, depth=d.length, location=mid); o=bpy.context.object; o.name=name; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(material); return o
# room
cube('polished floor',(0,0,-.09),(18,18,.18),floor)
cube('back wall',(0,5.4,2.5),(16,.15,5),wall)
cube('left wall',(-5.3,0,2.5),(.15,16,5),wall)
cube('back baseboard',(0,5.28,.13),(10.6,.09,.25),white,.012)
cube('back baseboard upper lip',(0,5.22,.27),(10.6,.09,.035),white,.008)
cube('left baseboard',(-5.21,0,.13),(.09,10.6,.25),white,.012)
cube('left baseboard upper lip',(-5.15,0,.27),(.09,10.6,.035),white,.008)
# desks, individual slim worktables
def desk(x,y,w=2.2,depth=.8):
 y=4.25+(y-4.25)*1.45
 cube('dark rectangular desktop',(x,y,.79),(w,depth,.055),top,.009)
 for xx in (-w/2+.1,w/2-.1):
  for yy in (-depth/2+.09,depth/2-.09):
   cyl('slender steel table leg',(x+xx,y+yy,.025),(x+xx,y+yy,.765),.022,steel,12)
# rows toward back
for y in (4.25,2.85,1.36,-.32):
 for x in (-3.05,-.82,1.41,3.64): desk(x,y,2.16,.76)
# chair molded bucket mesh and casters
def chair(x,y,rot=0):
 y=4.25+(y-4.25)*1.45
 def trans(p):
  a=rot; return (x+p[0]*math.cos(a)-p[1]*math.sin(a),y+p[0]*math.sin(a)+p[1]*math.cos(a),p[2])
 # saddle seat, elliptical padded surface
 bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=10,location=trans((0,0,.51))); o=bpy.context.object; o.name='molded seat'; o.scale=(.38,.34,.075); o.rotation_euler[2]=rot; o.data.materials.append(black); bpy.ops.object.shade_smooth()
 # curved back shell vertical, curved at sides
 verts=[]
 for z,half,yy in [(.50,.34,-.22),(.63,.36,-.26),(.91,.34,-.30),(1.02,.26,-.29)]:
  for i in range(9):
   t=-1+i/4; verts.append(trans((t*half,yy+0.12*t*t,z)))
 faces=[]
 for j in range(3):
  for i in range(8): faces.append((j*9+i,j*9+i+1,(j+1)*9+i+1,(j+1)*9+i))
 mesh=bpy.data.meshes.new('curved chair back mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); ob=bpy.data.objects.new('curved chair back',mesh); s.collection.objects.link(ob); ob.data.materials.append(black)
 sol=ob.modifiers.new('shell thickness','SOLIDIFY'); sol.thickness=.027
 sub=ob.modifiers.new('smooth shell','SUBSURF'); sub.levels=2
 for p in mesh.polygons:p.use_smooth=True
 cyl('chair pedestal',trans((0,0,.16)),trans((0,0,.49)),.032,steel)
 for k in range(5):
  a=k*math.tau/5; ex=.34*math.cos(a); ey=.34*math.sin(a)
  cyl('five star metal base',trans((0,0,.14)),trans((ex,ey,.09)),.025,steel,10)
  cyl('caster stem',trans((ex,ey,.09)),trans((ex,ey,.055)),.018,steel,10)
  # caster wheel, axis x
  p=trans((ex-.035,ey,.045)); q=trans((ex+.035,ey,.045)); cyl('black caster wheel',p,q,.047,rubber,12)
for x,y,r in [(-3.6,3.72,.1),(-1.36,3.75,0),(1.0,3.72,0),(3.3,3.7,0),(-3.25,2.25,.1),(-.95,2.2,0),(1.4,2.18,0),(3.6,2.2,0),(-3.4,.65,.25),(-1.0,.64,0),(1.42,.66,0),(3.6,.65,0),(-3.0,-1.15,-.45),(-.55,-1.17,-.12),(2.85,-1.2,.18)]: chair(x,y,r)
# plain tall white cupboards at rear corners
def cabinet(x,y):
 cube('white cupboard carcass',(x,y,.72),(.75,.45,1.44),white,.015)
 for dx in (-.18,.18):
  cube('cupboard door',(x+dx,y-.232,.73),(.345,.025,1.38),white,.004)
  cube('cupboard small handle',(x+dx+(.12 if dx<0 else -.12),y-.251,1.18),(.025,.018,.13),steel,.004)
cabinet(-4.48,4.68); cabinet(4.65,4.68)
def lamp(x,y):
 cyl('floor lamp base',(x,y,.025),(x,y,.055),.22,steel,24); cyl('lamp slim pole',(x,y,.04),(x,y,1.85),.018,steel,16)
 bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=.24, radius2=.14, depth=.44, location=(x,y,1.88)); bpy.context.object.name='tapered linen lampshade'; bpy.context.object.data.materials.append(shade)
lamp(-4.0,4.55); lamp(5.1,4.45)
# broad soft studio light
def area(name,loc,power,size,target):
 data=bpy.data.lights.new(name,'AREA'); data.energy=power; data.shape='DISK'; data.size=size; ob=bpy.data.objects.new(name,data); s.collection.objects.link(ob); ob.location=loc; ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
area('large overhead softbox',(0,-1,6),1100,7,(0,1,0)); area('front fill',(-3,-4,4),500,5,(0,2,1))
s.world.color=(.3,.3,.3)
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
s.render.filepath='/app/final.png'; bpy.ops.render.render(write_still=True)
