import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath="/app/initial.blend")
s=bpy.context.scene
random.seed(7)
def mat(name,color,rough=.5,metal=0):
 m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
 p=m.node_tree.nodes.get("Principled BSDF"); p.inputs["Base Color"].default_value=(*color,1); p.inputs["Roughness"].default_value=rough; p.inputs["Metallic"].default_value=metal
 return m
wall=mat("warm pale plaster",(.63,.48,.44)); trim=mat("white trim",(.8,.8,.78)); floor=mat("dark polished floor",(.008,.006,.005),.075,.15); top=mat("charcoal laminate",(.035,.033,.032),.45); metal=mat("silver metal",(.48,.49,.48),.23,.7); plastic=mat("chair graphite",(.12,.125,.12),.35); rubber=mat("caster rubber",(.025,.025,.025),.38); cabinet=mat("cabinet white",(.75,.75,.72)); shade=mat("warm shade",(.48,.43,.37),.7)
def cube(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: mod=o.modifiers.new("soft edges","BEVEL"); mod.width=bevel; mod.segments=3; o.modifiers.new("weighted normals","WEIGHTED_NORMAL")
 return o
def cyl(n,a,b,r,ma,vertices=16):
 a,b=Vector(a),Vector(b); d=b-a; bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=d.length,location=(a+b)/2); o=bpy.context.object; o.name=n; o.rotation_euler=d.to_track_quat("Z","Y").to_euler(); o.data.materials.append(ma); return o
cube("floor",(0,0,-.07),(15,18,.14),floor)
cube("back wall",(0,5,3),(30,.12,6),wall)
cube("left wall",(-5,0,3),(.12,10,6),wall)
cube("back skirting",(0,4.91,.13),(10,.08,.26),trim,.01)
cube("left skirting",(-4.91,0,.13),(.08,10,.26),trim,.01)
# table rows
for row,y in enumerate([-2.9,-.95,1.0,2.95]):
 for j,x in enumerate([-3.05,-1.0,1.05,3.1]):
  cube("tabletop",(x,y,.77),(2.0,.83,.055),top,.012)
  for dx in [-.87,.87]:
   for dy in [-.32,.32]: cyl("table leg",(x+dx,y+dy,.02),(x+dx,y+dy,.75),.024,metal)
# shell chair, mesh curved broad back and seat
def chair(x,y,angle=0):
 def p(dx,dy,z): return (x+dx*math.cos(angle)-dy*math.sin(angle), y+dx*math.sin(angle)+dy*math.cos(angle),z)
 # seat molded ellipsoid
 bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,location=p(0,0,.48)); o=bpy.context.object; o.name="molded chair seat"; o.scale=(.39,.34,.075); o.rotation_euler[2]=angle; o.data.materials.append(plastic); bpy.ops.object.shade_smooth()
 # curved back with broad rounded top profile
 verts=[]; faces=[]
 for iz,(z,w) in enumerate([(0.48,.27),(.57,.34),(.76,.38),(.96,.37),(1.07,.31),(1.10,.23)]):
  for k in range(9):
   u=(k-4)/4; verts.append(p(w*u,-.24-.06*(1-u*u)-.09*(z-.48),z))
 for iz in range(5):
  for k in range(8): a=iz*9+k; faces.append((a,a+1,a+10,a+9))
 mesh=bpy.data.meshes.new("curved back mesh"); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new("rounded chair back",mesh); s.collection.objects.link(o); o.data.materials.append(plastic)
 for q in mesh.polygons:q.use_smooth=True
 sol=o.modifiers.new("shell thickness","SOLIDIFY"); sol.thickness=.025
 sub=o.modifiers.new("rounded shell","SUBSURF"); sub.levels=2
 cyl("chair central post",p(0,0,.12),p(0,0,.46),.035,metal)
 for k in range(5):
  a=2*math.pi*k/5; dx=.38*math.cos(a); dy=.38*math.sin(a); cyl("chair base spoke",p(0,0,.14),p(dx,dy,.10),.025,metal); cyl("caster stem",p(dx,dy,.11),p(dx,dy,.055),.025,metal)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,location=p(dx,dy,.055)); w=bpy.context.object; w.name="caster wheel"; w.scale=(.055,.035,.05); w.data.materials.append(rubber)
for y in [-3.75,-1.8,.1,2.05]:
 for x in [-3.1,-1.05,1.05,3.1]: chair(x,y,0)
# cabinets at side walls
for x in [-4.55,4.55]:
 cube("white storage cabinet",(x,3.55,.64),(.72,.42,1.28),cabinet,.015)
 cube("cabinet door",(x,3.33,.67),(.63,.025,1.16),trim,.008)
 cube("door seam",(x,3.31,.67),(.012,.01,1.13),cabinet)
 # floor lamp beside storage
 xx=x+(.65 if x<0 else -.65); cyl("lamp stem",(xx,4.0,.02),(xx,4.0,1.78),.025,metal)
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=.23,radius2=.15,depth=.38,location=(xx,4,1.85)); bpy.context.object.name="tapered lamp shade"; bpy.context.object.data.materials.append(shade)
# broad soft illumination
world=s.world or bpy.data.worlds.new("World"); s.world=world; world.use_nodes=True; world.node_tree.nodes["Background"].inputs["Color"].default_value=(.7,.65,.62,1); world.node_tree.nodes["Background"].inputs["Strength"].default_value=.35
def area(loc,power,size,target):
 bpy.ops.object.light_add(type="AREA",location=loc); o=bpy.context.object; o.data.energy=power; o.data.shape="DISK"; o.data.size=size; o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
area((0,-2,5.8),1000,7,(0,1,0)); area((-4,1,4.5),350,5,(0,1,1))
s.cycles.samples=32
s.render.filepath="/app/final.png"
bpy.ops.wm.save_as_mainfile(filepath="/app/scene.blend")
bpy.ops.render.render(write_still=True)
