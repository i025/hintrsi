import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,m=0):
 a=bpy.data.materials.new(n); a.diffuse_color=(*c,1); a.use_nodes=True; p=a.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=m; return a
wall=mat('Warm blush plaster',(.57,.46,.41),.85)
white=mat('Ivory painted metal',(.78,.79,.76),.32)
top=mat('Charcoal laminate',(.045,.042,.04),.55)
shell=mat('Warm grey molded chair',(.18,.175,.16),.4)
chrome=mat('Polished steel',(.48,.53,.54),.22,.8)
rubber=mat('Grey caster wheels',(.12,.14,.14),.48)
floor=mat('Glossy dark brown floor',(.065,.048,.041),.075,.3)
shade=mat('Linen lampshade',(.52,.47,.38),.85)
def cube(n,p,d,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=p); o=bpy.context.object; o.name=n; o.dimensions=d; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 v=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=v.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object;o.name=n;o.rotation_euler=v.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for f in o.data.polygons:f.use_smooth=True
 return o
cube('Reflective floor',(0,-1,-.07),(22,22,.14),floor)
cube('Rear wall',(0,4,3.5),(18,.16,7),wall)
cube('Left wall',(-4.65,-2,3.5),(.16,12,7),wall)
cube('Rear skirting',(0,3.89,.13),(9.3,.055,.21),white)
cube('Left skirting',(-4.54,-2,.13),(.055,12,.21),white)
for y in [-2.05,.05,2.15]:
 for x in [-2.6,0,2.6]:
  cube('Thin rectangular desktop',(x,y,1.52),(2.53,.88,.055),top,.009)
  for dx in [-1.13,1.13]:
   for dy in [-.31,.31]:
    rod('Pale slender table leg',(x+dx,y+dy,.04),(x+dx,y+dy,1.49),.025,white)
  for dx in [-1.13,1.13]:cube('Under desk end rail',(x+dx,y,1.39),(.035,.73,.06),white)

def chair(x,y,angle=0):
 def P(a,b,z):return (x+a*math.cos(angle)-b*math.sin(angle),y+a*math.sin(angle)+b*math.cos(angle),z)
 # continuous sculpted shell: front seat to rising back
 rows=[(.36,.79,.34),(.21,.765,.40),(-.04,.77,.415),(-.25,.80,.415),(-.37,.95,.40),(-.42,1.29,.38),(-.44,1.62,.35),(-.43,1.74,.30)]
 verts=[]
 for yy,z,w in rows:
  for j in range(13):
   t=-1+2*j/12; verts.append(P(w*t,yy,z+.055*t*t))
 faces=[]
 for i in range(len(rows)-1):
  for j in range(12):a=i*13+j;faces.append((a,a+1,a+14,a+13))
 me=bpy.data.meshes.new('Curved shell mesh');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('Single piece molded chair shell',me);s.collection.objects.link(o);o.data.materials.append(shell)
 for f in me.polygons:f.use_smooth=True
 mod=o.modifiers.new('Smooth shell','SUBSURF');mod.levels=2;mod.render_levels=2
 mod=o.modifiers.new('Shell thickness','SOLIDIFY');mod.thickness=.025
 rod('Chair gas lift',P(0,0,.19),P(0,0,.76),.045,chrome)
 for i in range(5):
  a=2*math.pi*i/5+.3; dx=.38*math.cos(a);dy=.38*math.sin(a)
  rod('Five star base spoke',P(0,0,.22),P(dx,dy,.15),.028,chrome)
  rod('Caster fork',P(dx,dy,.08),P(dx,dy,.16),.025,chrome)
  rod('Caster wheel',P(dx-.045,dy,.065),P(dx+.045,dy,.065),.06,rubber)
for y in [-2.05,.05,2.15]:
 for x in [-2.6,0,2.6]:
  chair(x,y-.85 if y<0 else y+.55, (.32 if x==-2.6 else -.06) if y<0 else math.pi)
for x in [-3.95,4.02]:
 cube('Tall white storage cabinet',(x,2.35,.91),(.76,.48,1.82),white,.018)
 for dx in [-.18,.18]:
  cube('Cabinet inset door',(x+dx,2.095,.93),(.335,.035,1.66),white,.012)
  cube('Cabinet slim handle',(x+dx+(.1 if dx<0 else -.1),2.063,1.0),(.018,.025,.18),white,.005)
for x in [-3.5,3.75]:
 rod('Lamp standard',(x,2.75,.04),(x,2.75,2.38),.025,chrome)
 rod('Lamp circular foot',(x,2.75,.015),(x,2.75,.05),.23,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.25,radius2=.17,depth=.44,location=(x,2.75,2.47));bpy.context.object.name='Tapered linen floor lamp shade';bpy.context.object.data.materials.append(shade)

# Reposition the room and furnishings while retaining the initialized camera.
for obj in list(s.objects):
 if obj.type=='MESH':
  obj.location.x += 1.35
  obj.location.y -= 1.1

def area(n,p,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=p);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft room light',(0,-1,6),1200,7,(0,0,0))
area('Front window fill',(-3,-6,4.3),700,5,(0,1,1))
s.world.color=(.22,.22,.22)
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
