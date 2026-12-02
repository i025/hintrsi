import bpy, math, random
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
# Dimensions are in metres; preserve the initialized camera and rendering configuration.
def mat(n,c,r=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm plaster',(.57,.45,.40),.85); floor=mat('Glossy dark brown floor',(.045,.032,.026),.065); top=mat('Charcoal laminate',(.075,.072,.07),.48); white=mat('Ivory painted metal',(.7,.71,.69),.32); chrome=mat('Polished aluminum',(.42,.46,.48),.22,.85); shell=mat('Warm grey chair shell',(.16,.15,.135),.43); rubber=mat('Caster rubber',(.035,.038,.037),.55); shade=mat('Linen lampshade',(.46,.42,.34),.75)
def cube(n,loc,dim,m,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(m)
 if bevel: mod=o.modifiers.new('Soft manufactured edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,m):
 a,b=Vector(a),Vector(b); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=r,depth=(b-a).length,location=(a+b)/2); o=bpy.context.object; o.name=n; o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler(); o.data.materials.append(m); return o
cube('Floor',(0,0,-.10),(30,30,.2),floor)
cube('Back wall',(0,6.3,3.5),(25,.16,7),wall); cube('Left wall',(-5.5,0,3.5),(.16,13,7),wall)
cube('Left white skirting',(-5.39,0,.16),(.07,13,.19),white); cube('Back skirting',(0,6.18,.16),(11,.07,.19),white)
def table(x,y,i):
 cube('Desk %s top'%i,(x,y,1.47),(2.55,.92,.065),top,.015)
 for dx in [-1.15,1.15]:
  for dy in [-.34,.34]: rod('Desk %s leg'%i,(x+dx,y+dy,.035),(x+dx,y+dy,1.44),.027,white)
 # narrow apron tucked under top
 cube('Desk rear rail',(x,y+.34,1.36),(2.35,.035,.12),white)
def chair(x,y,ang,i):
 def pt(a,b,z):return (x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang),z)
 # Continuous shell: rounded seat flowing upward into a bowed back.
 verts=[]; faces=[]; rows=17; cols=17
 for j in range(rows):
  t=j/(rows-1)
  if t<.5:
   q=t*2; yy=.35-.60*q; zz=.86-.045*math.sin(q*math.pi)
  else:
   q=(t-.5)*2; yy=-.25-.13*math.sin(q*math.pi/2); zz=.86+.64*q
  for k in range(cols):
   u=k/(cols-1)*2-1; width=.35*(1-.13*max(0,(t-.8)/.2)); edge=.07*u*u
   verts.append(pt(u*width,yy+.055*u*u,zz+edge))
 for j in range(rows-1):
  for k in range(cols-1):a=j*cols+k; faces.append((a,a+1,a+1+cols,a+cols))
 mesh=bpy.data.meshes.new('Molded chair mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); o=bpy.data.objects.new('Chair %s curved shell'%i,mesh); s.collection.objects.link(o); o.data.materials.append(shell)
 for p in mesh.polygons:p.use_smooth=True
 mod=o.modifiers.new('Rounded shell','SUBSURF');mod.levels=2; mod=o.modifiers.new('Shell thickness','SOLIDIFY'); mod.thickness=.025
 rod('Chair gas lift',pt(0,0,.22),pt(0,0,.84),.045,chrome)
 for k in range(5):
  a=2*math.pi*k/5; dx=.38*math.cos(a);dy=.38*math.sin(a)
  rod('Chair star base',pt(0,0,.25),pt(dx,dy,.16),.028,chrome)
  rod('Caster fork',pt(dx,dy,.16),pt(dx,dy,.09),.023,chrome)
  p=pt(dx,dy,.07); rod('Caster wheel',(p[0]-.035,p[1],p[2]),(p[0]+.035,p[1],p[2]),.065,rubber)
for row,y in enumerate([-2.8,.05,2.85]):
 for col,x in enumerate([-1.95,.70,3.35]):
  table(x,y,str(row)+str(col)); chair(x+.12,y-.97,[-.48,.12,-.15][col] if row==0 else [3.05,3.2,3.0][col],str(row)+str(col))
def cabinet(x,y):
 cube('Tall white cupboard',(x,y,.94),(.85,.45,1.88),white,.015)
 for dx in [-.205,.205]:
  cube('Inset cupboard door',(x+dx,y-.24,.98),(.39,.035,1.70),white,.009)
  cube('Cupboard handle',(x+dx+(.12 if dx<0 else -.12),y-.27,.98),(.018,.025,.13),chrome,.005)
cabinet(-3.95,1.7); cabinet(5.0,2.6)
def lamp(x,y):
 rod('Floor lamp stem',(x,y,.04),(x,y,2.45),.022,chrome)
 bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.22,depth=.035,location=(x,y,.025));bpy.context.object.data.materials.append(chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.27,radius2=.18,depth=.43,location=(x,y,2.48));bpy.context.object.name='Tapered linen shade';bpy.context.object.data.materials.append(shade)
lamp(-3.5,2.8);lamp(5.75,2.8)
# Large soft sources outside the visible room.
def area(n,loc,power,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft ceiling',(-2,-2,6),950,6,(0,2,0));area('Front fill',(3,-5,5),650,5,(0,2,1))
s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.55,.51,.48,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.35
s.render.filepath='/app/final.png';s.render.threads_mode='FIXED';s.render.threads=8
s.cycles.samples=32;s.cycles.use_denoising=True
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend');bpy.ops.render.render(write_still=True)
