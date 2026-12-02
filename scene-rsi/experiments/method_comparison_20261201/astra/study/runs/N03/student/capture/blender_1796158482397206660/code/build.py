import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(8)
def mat(n,c,r=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm pale plaster',(.57,.45,.39),.85); white=mat('Ivory painted metal',(.8,.81,.79),.32); top=mat('Charcoal laminate',(.025,.024,.023),.48); shell=mat('Dark grey molded chair',(.12,.115,.105),.4); chrome=mat('Polished steel',(.5,.54,.55),.19,.85); wheel=mat('Grey caster rubber',(.12,.14,.14),.48); shade=mat('Linen shade',(.49,.45,.37),.9); floor=mat('Dark reflective floor',(.045,.033,.029),.09)
rear_shell=mat('Dark rear chair shells',(.035,.033,.030),.48)
def cube(n,loc,scale,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bev; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object;o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('Floor',(0,0,-.08),(25,28,.16),floor)
cube('Back wall',(0,6.7,4.1),(20,.18,8.2),wall)
cube('Left wall',(-5.5,-1,4.1),(.18,15.5,8.2),wall)
cube('Left skirting',(-5.38,-1,.17),(.07,15.5,.24),white)
cube('Rear skirting',(0,6.58,.17),(11,.07,.24),white)
# subtle floor joints
for x in range(-10,11):
 cube('Floor joint',(x*.8,0,.001),(.006,26,.002),top)
def table(x,y):
 cube('Thin dark desktop',(x,y,1.62),(2.8,1.02,.065),top,.012)
 for dx in [-1.28,1.28]:
  for dy in [-.4,.4]:rod('Slender white table leg',(x+dx,y+dy,.04),(x+dx,y+dy,1.59),.027,white)
def chair(x,y,ang=0,back_raise=0):
 def pt(a,b,z):return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 rod('Chair lift',pt(0,0,.2),pt(0,0,.88),.052,chrome)
 # continuous curved shell: seat extends forward (+y), back curves upward at rear
 verts=[]; faces=[]
 profile=[(.43,.88),(.3,.86),(.02,.85),(-.22,.88),(-.35,.98),(-.41,1.18),(-.44,1.43),(-.43,1.62)]
 for j,(yy,z) in enumerate(profile):
  for i in range(9):
   u=(i-4)/4; width=.43 if j<5 else [.46,.48,.46][j-5]
   crown=(.045*(1-u*u) if j==7 else .065*u*u)
   verts.append(pt(u*width,yy+.055*u*u,z+crown+back_raise*max(0,(z-.98)/.64)))
 for j in range(len(profile)-1):
  for i in range(8):a=j*9+i;faces.append((a,a+1,a+10,a+9))
 mesh=bpy.data.meshes.new('Curved shell mesh');mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new('Molded seat and back',mesh);s.collection.objects.link(o);o.data.materials.append(rear_shell if back_raise else shell)
 mod=o.modifiers.new('Smooth shell','SUBSURF');mod.levels=2;mod.render_levels=2;mod=o.modifiers.new('Shell thickness','SOLIDIFY');mod.thickness=.035
 for p in mesh.polygons:p.use_smooth=True
 for i in range(5):
  a=ang+i*2*math.pi/5; ex=x+.46*math.cos(a);ey=y+.46*math.sin(a)
  rod('Five star metal base',(x,y,.28),(ex,ey,.17),.035,chrome)
  rod('Caster fork',(ex,ey,.09),(ex,ey,.19),.024,chrome)
  rod('Caster wheel',(ex-.045,ey,.085),(ex+.045,ey,.085),.07,wheel)
for y in [-1.5,1.0,3.5]:
 for x in [-3.35,-.45,2.45]:
  if y == -1.5:
   table(x+.7,y+.55)
   offset={-3.35:0,-.45:-1.15,2.45:-1.0}[x]
   chair(x+.7+offset,y-.42+(.22 if x==-.45 else 0),{-3.35:-.45,-.45:-.42,2.45:.20}[x])
  else:
   table(x,y)
   chair(x,y+.65,math.pi,back_raise=.4)
# tall plain white cupboards flanking the desks
for x,y in [(-4.85,2.9),(4.05,4.65)]:
 cube('White storage cupboard',(x,y,.94),(.9,.48,1.88),white,.012)
 for dx in [-.215,.215]:
  cube('Recessed door',(x+dx,y-.255,.96),(.405,.035,1.76),white,.008)
  cube('Door inset',(x+dx,y-.278,.98),(.33,.012,1.58),white,.004)
  rod('Door pull',(x+dx+(.12 if dx<0 else -.12),y-.31,.85),(x+dx+(.12 if dx<0 else -.12),y-.31,1.05),.012,white)
def lamp(x,y):
 rod('Floor lamp stem',(x,y,.06),(x,y,2.55),.025,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=.22,depth=.04,location=(x,y,.04));bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.29,radius2=.19,depth=.43,location=(x,y,2.55));bpy.context.object.name='Tapered fabric lampshade';bpy.context.object.data.materials.append(shade)
lamp(-4.5,4.1);lamp(3.7,4.9)
s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.72,.67,.61,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.45
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Broad ceiling illumination',(0,-1,6.5),1100,7,(0,1,0));area('Soft front daylight',(-3,-6,4.5),750,5,(0,2,1))
# Bounded composition revision: move the room assembly, never the official camera.
for o in list(s.objects):
 if o.type == 'MESH':
  o.location.x += 1.65
  o.location.y -= 1.5
floor.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.025
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
