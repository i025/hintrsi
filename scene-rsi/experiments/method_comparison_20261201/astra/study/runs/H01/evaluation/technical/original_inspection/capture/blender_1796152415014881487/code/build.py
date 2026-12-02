import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,m=0):
 a=bpy.data.materials.new(n); a.diffuse_color=(*c,1); a.use_nodes=True
 p=a.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=m
 return a
wall=mat('Warm plaster',(.55,.43,.38),.85); white=mat('Ivory enamel',(.72,.73,.71),.35)
top=mat('Charcoal laminate',(.025,.023,.022),.72); shell=mat('Graphite chair shell',(.09,.085,.077),.4)
chrome=mat('Brushed chrome',(.43,.46,.46),.22,.8); floor=mat('Polished dark brown floor',(.055,.038,.03),.09)
shade=mat('Linen shades',(.48,.44,.36),.85)
def box(n,loc,dim,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bev; mod.segments=3; o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
box('Floor',(0,0,-.06),(30,30,.12),floor)
box('Left wall',(-3.9,1,4),(.15,24,8),wall)
box('Back wall',(1,5.4,4),(12.6,.15,8),wall)
box('Left skirting',(-3.79,1,.13),(.07,24,.26),white)
box('Back skirting',(1,5.29,.13),(12.5,.07,.26),white)
for row,y in enumerate([-2.1,.05,2.2]):
 for col,x in enumerate([-3.25,-.35,2.55]):
  box('Table %d %d top'%(row,col),(x,y,1.63),(2.82,.94,.075),top,.012)
  for dx in [-1.29,1.29]:
   for dy in [-.36,.36]:rod('Table slender leg',(x+dx,y+dy,.02),(x+dx,y+dy,1.59),.028,white)

def chair(x,y,ang):
 def pt(a,b,c):return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),c)
 # Continuous curved seat and back, front at local negative Y
 profiles=[(-.46,.94),(-.36,.91),(-.15,.89),(.12,.91),(.29,.99),(.36,1.18),(.40,1.43),(.43,1.68),(.42,1.77)]
 verts=[]; faces=[]; N=12
 for j,(yy,z) in enumerate(profiles):
  width=.47 if j<6 else .45-(j-6)*.012
  for i in range(N+1):
   t=-1+2*i/N; xx=width*t
   zz=z+.055*t*t
   if j==8:zz-=.09*abs(t)**6
   verts.append(pt(xx,yy+.045*t*t,zz))
 for j in range(len(profiles)-1):
  for i in range(N):a=j*(N+1)+i; faces.append((a,a+1,a+N+2,a+N+1))
 me=bpy.data.meshes.new('Molded shell mesh'); me.from_pydata(verts,[],faces); me.update(); o=bpy.data.objects.new('Curved chair seat and back',me); s.collection.objects.link(o); o.data.materials.append(shell)
 sub=o.modifiers.new('Smooth shell','SUBSURF'); sub.levels=2
 so=o.modifiers.new('Shell thickness','SOLIDIFY');so.thickness=.035
 for p in me.polygons:p.use_smooth=True
 rod('Gas lift',pt(0,0,.22),pt(0,0,.9),.047,chrome)
 for i in range(5):
  a=2*math.pi*i/5; xx=.46*math.cos(a); yy=.46*math.sin(a)
  rod('Star base spoke',pt(0,0,.27),pt(xx,yy,.18),.035,chrome)
  rod('Caster fork',pt(xx,yy,.11),pt(xx,yy,.2),.026,chrome)
  rod('Caster wheel',pt(xx-.055,yy,.085),pt(xx+.055,yy,.085),.084,chrome)
for x,a in [(-3.8,2.25),(-.55,2.85),(3.05,3.0)]:chair(x,-3.15,a)
for y in [1.03,3.18]:
 for x in [-3.25,-.35,2.55]:chair(x,y,math.pi)
for x,y in [(-4.63,.55),(4.15,2.0)]:
 box('White storage cabinet',(x,y,1.07),(.95,.48,2.14),white,.025)
 for dx in [-.225,.225]:
  box('Inset cabinet door',(x+dx,y-.254,1.08),(.42,.035,2.02),white,.012)
  rod('Door handle',(x+dx+(.14 if dx<0 else -.14),y-.29,1.0),(x+dx+(.14 if dx<0 else -.14),y-.29,1.18),.014,white)
for x,y in [(-4.35,2.0),(5.05,2.5)]:
 rod('Floor lamp stem',(x,y,.08),(x,y,2.65),.026,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.25,depth=.05,location=(x,y,.045)); bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.32,radius2=.21,depth=.48,location=(x,y,2.7)); bpy.context.object.name='Tapered linen lampshade'; bpy.context.object.data.materials.append(shade)
# Bounded layout revision: translate furniture together, preserving assemblies.
for obj in list(s.objects):
 if obj.type == 'MESH' and obj.name not in {'Floor','Left wall','Back wall','Left skirting','Back skirting'}:
  obj.location.x += 1.45
  obj.location.y -= .85
# Compress the grouping horizontally, including world-space chair meshes.
for obj in list(s.objects):
 if obj.type == 'MESH' and obj.name not in {'Floor','Left wall','Back wall','Left skirting','Back skirting'}:
  from mathutils import Matrix
  obj.matrix_world = Matrix.Translation((.35,0,0)) @ Matrix.Diagonal((.9,1,.82,1)) @ obj.matrix_world
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Broad ceiling illumination',(0,-1,6.5),1100,7,(0,0,0))
area('Soft frontal light',(-3,-6,5),650,5,(0,1,1))
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
