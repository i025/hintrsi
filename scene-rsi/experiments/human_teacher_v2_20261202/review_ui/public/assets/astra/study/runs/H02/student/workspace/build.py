import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,m=0):
 a=bpy.data.materials.new(n); a.diffuse_color=(*c,1); a.use_nodes=True
 p=a.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=m
 return a
wall=mat('Warm pale plaster',(.57,.46,.40),.85)
white=mat('Ivory painted supports',(.78,.78,.75),.35)
top=mat('Charcoal desktop',(.065,.064,.062),.46)
shell=mat('Warm gray molded chair',(.14,.14,.13),.38)
metal=mat('Polished chair steel',(.39,.43,.44),.23,.8)
rubber=mat('Gray caster rubber',(.07,.08,.08),.55)
floor=mat('Dark polished floor',(.028,.022,.020),.095,.18)
shade=mat('Taupe linen shade',(.48,.44,.37),.83)
def cube(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('Reflective floor',(0,0,-.08),(24,24,.16),floor)
cube('Rear wall',(0,5.5,4),(19,.15,8),wall)
cube('Left wall',(-5.5,0,4),(.15,18,8),wall)
cube('Rear skirting',(0,5.39,.14),(11,.07,.28),white)
cube('Left skirting',(-5.39,0,.14),(.07,18,.28),white)
# Nine independent rectangular desks
for row,y in enumerate([-2.7,-.15,2.1]):
 for col,x in enumerate([-1.95,.95,3.85]):
  cube('Desktop %d %d'%(row,col),(x,y,1.57),(2.82,1.02,.065),top,.012)
  for dx in [-1.23,1.23]:
   for dy in [-.39,.39]:rod('Slender desk leg',(x+dx,y+dy,.02),(x+dx,y+dy,1.54),.033,white)

def chair(x,y,ang):
 def pt(a,b,c):return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),c)
 # continuous curved seat and back, forward direction +Y
 profile=[(.46,.79,.33),(.36,.77,.43),(.12,.76,.46),(-.13,.79,.46),(-.30,.87,.44),(-.37,1.05,.43),(-.40,1.31,.40),(-.43,1.57,.35),(-.43,1.64,.30)]
 verts=[]
 for yy,z,w in profile:
  for j in range(9):
   u=-1+2*j/8; verts.append(pt(w*u,yy,z+.055*u*u + (.23*max(0,(z-.85)/.79) if y> -2 else 0)))
 faces=[]
 for i in range(len(profile)-1):
  for j in range(8):a=i*9+j; faces.append((a,a+1,a+10,a+9))
 mesh=bpy.data.meshes.new('Curved shell mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('One piece rounded chair shell',mesh); s.collection.objects.link(o); o.data.materials.append(shell)
 mod=o.modifiers.new('Smooth shell','SUBSURF'); mod.levels=2
 mod=o.modifiers.new('Shell thickness','SOLIDIFY'); mod.thickness=.038
 for p in mesh.polygons:p.use_smooth=True
 rod('Seat attachment',pt(0,-.16,.72),pt(0,.22,.72),.08,metal)
 rod('Chair central stem',pt(0,0,.20),pt(0,0,.75),.045,metal)
 for k in range(5):
  t=2*math.pi*k/5; a=.43*math.cos(t); b=.43*math.sin(t)
  rod('Five star spoke',pt(0,0,.23),pt(a,b,.16),.032,metal)
  rod('Caster fork',pt(a,b,.11),pt(a,b,.18),.024,metal)
  p=pt(a,b,.085); rod('Caster wheel',(p[0]-.045,p[1],p[2]),(p[0]+.045,p[1],p[2]),.075,rubber)
for row,y in enumerate([-2.7,-.15,2.1]):
 for col,x in enumerate([-1.95,.95,3.85]):
  chair(x + (.65 if row==0 and col==0 else 0),y-.88 if row==0 else y+.72, [1.15,-.15,-.28][col] if row==0 else math.pi+[.20,-.08,-.12][col])

def cabinet(x,y):
 cube('White storage cabinet',(x,y,.94),(.92,.48,1.88),white,.018)
 for dx in [-.225,.225]:
  cube('Cabinet framed door',(x+dx,y-.25,.97),(.435,.035,1.73),white,.008)
  cube('Inset door field',(x+dx,y-.273,.97),(.35,.015,1.59),white,.006)
  rod('Small handle',(x+dx+(.13 if dx<0 else -.13),y-.30,.92),(x+dx+(.13 if dx<0 else -.13),y-.30,1.08),.012,metal)
def lamp(x,y):
 rod('Lamp stem',(x,y,.08),(x,y,2.4),.025,metal)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.22,depth=.045,location=(x,y,.04)); bpy.context.object.data.materials.append(metal)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.32,radius2=.21,depth=.48,location=(x,y,2.45)); bpy.context.object.name='Tapered floor lamp shade'; bpy.context.object.data.materials.append(shade)
cabinet(-3.75,1.65); lamp(-3.25,2.60)
cabinet(4.95,3.55); lamp(5.95,3.7)
world=bpy.data.worlds.new('Room ambient') if not s.world else s.world;s.world=world;world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.62,.57,.52,1);world.node_tree.nodes['Background'].inputs[1].default_value=.45
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Broad ceiling illumination',(0,-.5,6.5),1100,7,(0,0,0))
area('Soft front daylight',(-3,-5,4.5),650,5,(0,1,1))
s.render.filepath='/app/final.png'
s.render.threads_mode='FIXED';s.render.threads=8
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
