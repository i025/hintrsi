import bpy, math, random
from mathutils import Vector
random.seed(2)
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene

def mat(name,c,rough=.5,metal=0):
 m=bpy.data.materials.new(name); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm blush plaster',(.65,.51,.48),.9); trim=mat('White painted trim',(.81,.8,.78),.48); floor=mat('Polished dark brown floor',(.11,.075,.067),.12,.12); top=mat('Charcoal laminate desktops',(.095,.09,.088),.42); chrome=mat('Brushed metal',(.42,.43,.42),.25,.7); shell=mat('Dark grey chair shell',(.105,.105,.10),.43); white=mat('Cabinet white',(.8,.8,.79),.5); shade=mat('Linen lampshade',(.53,.49,.43),.8); black=mat('Caster rubber',(.035,.035,.033),.5)
def cube(n,loc,scale,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=bev; mod.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); mid=(Vector(a)+Vector(b))/2; bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=r,depth=d.length,location=mid); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat('Z','Y').to_euler(); o.data.materials.append(ma); return o
# room
cube('Floor',(0,0,-.08),(16,16,.16),floor)
cube('Back wall',(0,4.2,2.5),(16,.12,5),wall)
cube('Left wall',(-4.5,-1,2.5),(.12,10.5,5),wall)
cube('Back skirting',(0,4.08,.105),(9,.07,.21),trim,.012)
cube('Left skirting',(-4.42,-1,.105),(.07,10,.21),trim,.012)
# tables aligned across room
def table(x,y,w=2.1,d=.72):
 cube('Thin dark table top',(x,y,.76),(w,d,.045),top,.012)
 for dx in [-w/2+.09,w/2-.09]:
  for dy in [-d/2+.09,d/2-.09]: rod('Tubular table leg',(x+dx,y+dy,.02),(x+dx,y+dy,.74),.019,chrome)
# three rows in repeated segments
for y in [2.25,.75,-1.05]:
 for x in [-3.0,-.35,2.3,4.95]: table(x,y,2.62,1.05)
# seat shell custom smooth curved surface, seat faces forward (-y)
def chair(x,y,angle=0):
 def tr(p):
  a=angle; return (x+p[0]*math.cos(a)-p[1]*math.sin(a),y+p[0]*math.sin(a)+p[1]*math.cos(a),p[2])
 # unified curving bucket: mesh spanning seat to upright back
 rows=[(-.34,.47,.30),(-.22,.44,.39),(0,.45,.43),(.22,.52,.42),(.30,.68,.39),(.31,.93,.34),(.27,1.03,.27)]
 verts=[]
 for yy,z,w in rows:
  for k in range(9):
   t=(k-4)/4; verts.append(tr((w*t,yy,z+.055*t*t)))
 faces=[]
 for j in range(len(rows)-1):
  for k in range(8):
   a=j*9+k; faces.append((a,a+1,a+10,a+9))
 mesh=bpy.data.meshes.new('Molded shell mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('Curved molded chair shell',mesh); s.collection.objects.link(o); o.data.materials.append(shell)
 for p in mesh.polygons:p.use_smooth=True
 mod=o.modifiers.new('Shell thickness','SOLIDIFY'); mod.thickness=.025
 sub=o.modifiers.new('Rounded edges','SUBSURF'); sub.levels=2
 rod('Chair center post',tr((0,0,.13)),tr((0,0,.46)),.028,chrome)
 for i in range(5):
  a=i*math.tau/5; xx=.34*math.cos(a); yy=.34*math.sin(a)
  rod('Chair star base',tr((0,0,.13)),tr((xx,yy,.08)),.022,chrome)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=1,location=tr((xx,yy,.045))); o=bpy.context.object; o.name='Caster wheel'; o.scale=(.055,.035,.045); o.data.materials.append(black)
for y in [1.65,.05,-1.95]:
 for x in [-2.8,-.15,2.5]: chair(x,y,random.uniform(-.35,.35))
# cabinets
for x in [-3.7,3.75]:
 cube('White cabinet',(x,3.65,.56),(.7,.48,1.12),white,.015)
 for dx in [-.18,.18]: cube('Cabinet door',(x+dx,3.395,.58),(.33,.018,1.02),white,.005)
# floor lamps
for x in [-3.35,4.18]:
 rod('Lamp stem',(x,3.25,.04),(x,3.25,1.75),.018,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.18,radius2=.11,depth=.35,location=(x,3.25,1.81)); bpy.context.object.name='Fabric lampshade'; bpy.context.object.data.materials.append(shade)
# broad soft illumination
world=s.world or bpy.data.worlds.new('World'); s.world=world; world.use_nodes=True; world.node_tree.nodes['Background'].inputs['Color'].default_value=(.8,.72,.7,1); world.node_tree.nodes['Background'].inputs['Strength'].default_value=.5
for loc,power,size in [((0,-1,5),700,5),((-3,1,3.8),300,3),((4,1,4),350,3)]:
 bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape='DISK'; o.data.size=size; o.rotation_euler=(Vector((0,1,0))-o.location).to_track_quat('-Z','Y').to_euler()
s.render.filepath='/app/final.png'; bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend'); bpy.ops.render.render(write_still=True)
