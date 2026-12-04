import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
S=bpy.context.scene
# retain official camera and render settings
for o in list(bpy.data.objects):
    if o != S.camera: bpy.data.objects.remove(o, do_unlink=True)
def mat(n,c,rough=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm blush plaster',(.66,.52,.49),.9); floor=mat('polished dark brown floor',(.18,.12,.105),.12); white=mat('white painted trim',(.83,.82,.79),.55); top=mat('charcoal laminate desktops',(.095,.09,.09),.54); legs=mat('brushed silver metal',(.48,.48,.46),.25,.7); chairmat=mat('charcoal gray molded plastic',(.12,.12,.115),.44); black=mat('black casters',(.035,.035,.035),.4); shade=mat('warm taupe fabric',(.48,.43,.38),.8)
def cube(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel:
  mod=o.modifiers.new('soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,a,b,r,ma,verts=16):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
cube('floor',(0,0,-.09),(25,25,.18),floor)
cube('back wall',(0,5.6,3),(16,.15,6),wall)
cube('left wall',(-5.1,0,3),(.15,11.2,6),wall)
cube('back baseboard',(0,5.49,.14),(10,.06,.28),white,.012)
cube('left baseboard',(-5.0,0,.14),(.06,11,.28),white,.012)
cube('left baseboard cap',(-4.96,0,.27),(.10,11,.035),white,.01)
def desk(x,y,w=1.9,d=.68):
 cube('dark rectangular tabletop',(x,y,.79),(w,d,.065),top,.012)
 for xx in (x-w/2+.10,x+w/2-.10):
  for yy in (y-d/2+.09,y+d/2-.09): cyl('table tubular leg',(xx,yy,.03),(xx,yy,.76),.025,legs)
# parallel classroom rows
for y in (3.9,2.35,.72):
 for x in (-2.85,-.88,1.09,3.06): desk(x,y)
# foreground partial row
for x in (-2.85,-.88,1.09,3.06): desk(x,-1.15)
def chair(x,y,ang=0):
 # molded chair faces forward +y; sculpt shell from stacked elliptical profiles
 # seat surface
 cube('chair seat',(x,y,.48),(.56,.52,.09),chairmat,.14)
 # curved back: mesh across width and height
 verts=[]; faces=[]
 for j in range(7):
  t=j/6; z=.49+.64*t; yy=y-.24-.09*t; width=.29*(1-.17*t)
  for i in range(9):
   u=(i-4)/4; verts.append((x+u*width,yy+.075*u*u,z+.02*(1-u*u)))
 for j in range(6):
  for i in range(8):
   a=j*9+i; faces.append((a,a+1,a+10,a+9))
 me=bpy.data.meshes.new('curved shell mesh'); me.from_pydata(verts,[],faces); me.update(); o=bpy.data.objects.new('molded chair back',me); bpy.context.collection.objects.link(o); o.data.materials.append(chairmat)
 sol=o.modifiers.new('shell thickness','SOLIDIFY'); sol.thickness=.035
 bev=o.modifiers.new('rounded rim','BEVEL'); bev.width=.035; bev.segments=3
 sub=o.modifiers.new('smooth surface','SUBSURF'); sub.levels=2
 for p in me.polygons: p.use_smooth=True
 cyl('chair central post',(x,y,.12),(x,y,.46),.038,legs)
 for i in range(5):
  a=i*2*math.pi/5; ex=x+.32*math.cos(a); ey=y+.32*math.sin(a)
  cyl('five star base',(x,y,.13),(ex,ey,.085),.025,legs)
  cyl('caster stem',(ex,ey,.045),(ex,ey,.10),.017,legs)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=6,location=(ex,ey,.04)); o=bpy.context.object; o.name='small caster'; o.scale=(.055,.038,.04); o.data.materials.append(black)
for y in (3.38,1.84,.18,-1.72):
 for x in (-2.85,-.88,1.09,3.06): chair(x,y)
# tall narrow cabinets at back corners
for x in (-4.25,4.1):
 cube('white storage cabinet',(x,5.22,.63),(.68,.5,1.26),white,.015)
 for dx in (-.17,.17):
  cube('cabinet door',(x+dx,4.959,.65),(.315,.025,1.12),white,.008)
  cube('door inset seam',(x+dx,4.942,1.15),(.23,.008,.012),legs)
# floor lamps with tapered shades
for x,y in [(-3.75,5.05),(4.55,4.55)]:
 cyl('floor lamp foot',(x,y,.025),(x,y,.05),.19,legs,32); cyl('floor lamp pole',(x,y,.05),(x,y,1.75),.016,legs)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.23,radius2=.14,depth=.40,location=(x,y,1.78)); bpy.context.object.name='tapered fabric lampshade'; bpy.context.object.data.materials.append(shade)
# broad ambient light
world=S.world
if world:
 world.use_nodes=True; world.node_tree.nodes['Background'].inputs['Color'].default_value=(.8,.75,.72,1); world.node_tree.nodes['Background'].inputs['Strength'].default_value=.6
def light(loc,energy,size):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=energy; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector((0,2,0))-o.location).to_track_quat('-Z','Y').to_euler()
light((0,-2,6),1000,7); light((1,4,5),600,5)
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
S.render.filepath='/app/final.png'; bpy.ops.render.render(write_still=True)
