import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
random.seed(3)
def mat(n,c,r=.5,m=0):
 a=bpy.data.materials.new(n); a.diffuse_color=(*c,1); a.use_nodes=True; p=a.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=r;p.inputs['Metallic'].default_value=m;return a
wall=mat('Warm blush plaster',(.57,.45,.40),.85); white=mat('Ivory painted metal',(.78,.79,.76),.32); top=mat('Charcoal laminate',(.075,.073,.069),.52); shell=mat('Warm graphite molded plastic',(.16,.155,.14),.4); chrome=mat('Polished steel',(.48,.52,.52),.19,.85); rubber=mat('Caster rubber',(.08,.085,.08),.43); floor=mat('Dark reflective brown flooring',(.055,.037,.029),.085); shade=mat('Beige fabric',(.48,.44,.36),.8)
def cube(n,loc,scale,ma,bev=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(ma)
 if bev: mod=o.modifiers.new('Soft edges','BEVEL');mod.width=bev;mod.segments=3;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a);bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
cube('Reflecting floor',(0,0,-.08),(24,28,.16),floor)
cube('Back wall',(0,6,3.6),(20,.16,7.2),wall)
cube('Left wall',(-5.4,-1,3.6),(.16,14,7.2),wall)
cube('Back skirting',(0,5.88,.17),(20,.08,.24),white)
cube('Left skirting',(-5.29,-1,.17),(.08,14,.24),white)
# long classroom tables, three columns by three rows
for row,y in enumerate([-1.15,.6,3.0]):
 for col,x in enumerate([-2.65,.35,3.55]):
  # Trim overlapping coplanar surfaces at neighboring midpoints.
  tx,tw=[(-2.71,3.10),(.40,3.08),(3.56,3.20)][col]
  cube('Desk top %s %s'%(row,col),(tx,y,1.42),(tw,1.03,.075),top,.012)
  for dx in [-1.43,1.43]:
   for dy in [-.37,.37]:rod('Slender ivory table leg',(x+dx,y+dy,.05),(x+dx,y+dy,1.39),.035,white)
  rod('Under desk rail',(x-1.43,y+.34,1.24),(x+1.43,y+.34,1.24),.025,white)
# single continuous curved chair shell mesh using horizontal profiles
# chairs face +Y, backs on -Y

def chair(x,y,angle=0):
 def tr(p):
  a,b,z=p;return (x+a*math.cos(angle)-b*math.sin(angle),y+a*math.sin(angle)+b*math.cos(angle),z)
 profiles=[(.46,.84,.34),(.28,.83,.44),(-.05,.85,.45),(-.27,.94,.44),(-.38,1.13,.45),(-.44,1.43,.46),(-.45,1.63,.43),(-.45,1.69,.36)]
 verts=[]
 for k,(yy,z,w) in enumerate(profiles):
  for j in range(9):
   u=(j-4)/4
   crown=.07 if k<4 else (-.035 if k<6 else -.065)
   verts.append(tr((u*w,yy+.035*u*u if k>=4 else yy,z+crown*u*u)))
 faces=[]
 for k in range(len(profiles)-1):
  for j in range(8):i=k*9+j;faces.append((i,i+1,i+10,i+9))
 me=bpy.data.meshes.new('Curved shell');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('Sculpted chair seat and back',me);s.collection.objects.link(o);o.data.materials.append(shell)
 mod=o.modifiers.new('Shell smoothing','SUBSURF');mod.levels=2;mod.render_levels=2;mod=o.modifiers.new('Plastic thickness','SOLIDIFY');mod.thickness=.035
 for p in me.polygons:p.use_smooth=True
 rod('Gas lift',tr((0,0,.22)),tr((0,0,.84)),.055,chrome)
 for i in range(5):
  a=2*math.pi*i/5+.2;px=.47*math.cos(a);py=.47*math.sin(a)
  rod('Star base spoke',tr((0,0,.27)),tr((px,py,.19)),.035,chrome)
  rod('Caster stem',tr((px,py,.10)),tr((px,py,.21)),.025,chrome)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=1,location=tr((px,py,.095)));o=bpy.context.object;o.name='Caster wheel';o.scale=(.085,.055,.085);o.data.materials.append(rubber)
for row,y in enumerate([-2.05,-.25,2.15]):
 for col,x in enumerate([-2.65,.35,3.55]):
  angle = [-.85,-.38,.30][col] if row == 0 else [-.18,.08,.12][col]
  chair(x,y,angle)
# cabinets near side walls
for x in [-4.75,4.65]:
 y=2.15
 cube('White storage cabinet',(x,y,1.0),(.88,.52,2.0),white,.025)
 for dx in [-.215,.215]:
  cube('Inset cabinet door',(x+dx,y-.28,1.03),(.40,.035,1.85),white,.014)
  cube('Door recessed panel',(x+dx,y-.304,1.04),(.31,.012,1.65),white,.008)
# tall lamps
for x in [-4.25,4.25]:
 y=4.0
 rod('Lamp upright',(x,y,.08),(x,y,2.72),.024,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.25,depth=.045,location=(x,y,.04));bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.29,radius2=.19,depth=.48,location=(x,y,2.75));bpy.context.object.name='Tapered fabric lampshade';bpy.context.object.data.materials.append(shade)
# Bounded layout and material revision after first render
for o in list(s.objects):
 if o.type == 'MESH' and o.name not in ['Reflecting floor','Back wall','Left wall','Back skirting','Left skirting']:
  o.location.x += .7
  o.location.y -= 1.0
for material, color in [(top,(.028,.027,.025)),(shell,(.075,.072,.065)),(floor,(.018,.012,.009))]:
 material.diffuse_color=(*color,1)
 material.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*color,1)
# large soft lighting
s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.65,.59,.53,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.5
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Broad ceiling softbox',(0,-1,6.5),1600,7,(0,1,0));area('Front ambient', (1,-7,5),900,6,(0,2,1))
s.render.threads_mode='FIXED';s.render.threads=8
s.cycles.samples=32
s.cycles.use_denoising=True
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
