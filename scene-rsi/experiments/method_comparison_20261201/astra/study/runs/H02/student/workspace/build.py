import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(n,c,r=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=metal; return m
wall=mat('warm plaster',(.56,.44,.38),.88); white=mat('ivory painted metal',(.78,.78,.74),.32); top=mat('charcoal desktop',(.065,.063,.06),.62); shell=mat('warm grey molded chair',(.14,.135,.12),.42); chrome=mat('polished chair base',(.43,.47,.48),.23,.8); rubber=mat('caster rubber',(.045,.05,.048),.6); floor=mat('polished dark floor',(.055,.043,.037),.095); shade=mat('taupe fabric',(.45,.41,.34),.9)
def cube(n,loc,scale,m,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(m)
 if bevel: b=o.modifiers.new('soft edges','BEVEL'); b.width=bevel; b.segments=3; o.modifiers.new('normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,m):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(m); return o
cube('floor',(0,0,-.07),(30,30,.14),floor)
cube('rear wall',(0,5.2,3.5),(24,.15,7),wall)
cube('left wall',(-4.7,-1,3.5),(.15,12.5,7),wall)
cube('left skirting',(-4.60,-1,.15),(.07,12.5,.24),white)
cube('back skirting',(0,5.10,.15),(20,.07,.24),white)
for row,y in enumerate([-2.1,.05,2.2]):
 for col,x in enumerate([-2.8,-.05,2.7]):
  cube('desk %d %d top'%(row,col),(x,y,1.48),(2.68,.94,.065),top,.008)
  for dx in [-1.21,1.21]:
   for dy in [-.36,.36]: rod('pale desk leg',(x+dx,y+dy,.025),(x+dx,y+dy,1.45),.025,white)
  for dy in [-.35,.35]: cube('under desk rail',(x,y+dy,1.38),(2.46,.025,.07),white)

def chair(x,y,angle):
 def p(a,b,c): return (x+a*math.cos(angle)-b*math.sin(angle),y+a*math.sin(angle)+b*math.cos(angle),c)
 # continuous seat curling upward into back; front is local +Y
 verts=[]; faces=[]
 profile=[(.40,.80),(.29,.78),(.10,.77),(-.12,.79),(-.28,.85),(-.36,1.00),(-.40,1.35),(-.43,1.72),(-.44,1.82)]
 for j,(yy,zz) in enumerate(profile):
  w=[.40,.45,.46,.45,.43,.41,.40,.36,.30][j]
  for i in range(13):
   u=-1+2*i/12; verts.append(p(w*u,yy+.07*u*u,zz+.055*u*u))
 for j in range(len(profile)-1):
  for i in range(12): a=j*13+i; faces.append((a,a+1,a+14,a+13))
 me=bpy.data.meshes.new('shell mesh'); me.from_pydata(verts,[],faces); me.update(); o=bpy.data.objects.new('continuous curved chair shell',me); s.collection.objects.link(o); o.data.materials.append(shell)
 sub=o.modifiers.new('molded smooth curvature','SUBSURF'); sub.levels=2; sol=o.modifiers.new('shell thickness','SOLIDIFY'); sol.thickness=.025
 for f in me.polygons:f.use_smooth=True
 rod('gas lift',p(0,0,.18),p(0,0,.78),.04,chrome)
 for k in range(5):
  a=k*2*math.pi/5; xx=.40*math.cos(a); yy=.40*math.sin(a)
  rod('star spoke',p(0,0,.23),p(xx,yy,.16),.028,chrome)
  rod('caster swivel',p(xx,yy,.10),p(xx,yy,.19),.025,chrome)
  rod('caster wheel',p(xx-.045,yy,.085),p(xx+.045,yy,.085),.075,rubber)
for row,y in enumerate([-2.1,.05,2.2]):
 for col,x in enumerate([-2.8,-.05,2.7]):
  chair(x+(.3 if row==0 else 0),y+(-.86 if row==0 else .62),[-.65,-.35,-.12][col] if row==0 else 0)
# white tall storage cabinets
for x,y in [(-4.12,1.65),(4.05,3.0)]:
 cube('storage cabinet carcass',(x,y,.95),(.85,.48,1.9),white,.018)
 for dx in [-.205,.205]:
  cube('inset cabinet door',(x+dx,y-.253,.96),(.39,.035,1.78),white,.008)
  cube('door raised inset',(x+dx,y-.278,.96),(.32,.018,1.63),white,.004)
for x,y in [(-3.9,2.9),(4.7,3.6)]:
 rod('lamp stem',(x,y,.05),(x,y,2.55),.023,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=.29,radius2=.17,depth=.43,location=(x,y,2.56)); bpy.context.object.name='tapered fabric lampshade'; bpy.context.object.data.materials.append(shade)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.22,depth=.035,location=(x,y,.025)); bpy.context.object.data.materials.append(chrome)
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.name=n; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('large soft ceiling',(-1,-1,6),1500,7,(0,0,0)); area('front soft light',(1,-7,4.5),650,5,(0,1,1))
# Move complete furnishings together without changing the official camera.
for o in list(s.objects):
 if o.type == 'MESH' and o.name not in ['floor','rear wall','left wall','left skirting','back skirting']:
  o.location.x += 1.0
  o.location.y -= .6
floor.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.035
floor.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.016,.012,.01,1)
bpy.data.objects['left wall'].location.x += .8
bpy.data.objects['left skirting'].location.x += .8
s.world.color=(.22,.22,.22)
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
