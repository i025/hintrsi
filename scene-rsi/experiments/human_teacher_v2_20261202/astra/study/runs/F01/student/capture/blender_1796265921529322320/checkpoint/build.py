import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/app/initial.blend')
s=bpy.context.scene
for o in list(bpy.data.objects):
 if o.type!='CAMERA': bpy.data.objects.remove(o,do_unlink=True)
def mat(n,c,r=.5,metal=0):
 m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); m.use_nodes=True; p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=r; p.inputs['Metallic'].default_value=metal; return m
wall=mat('Warm blush plaster',(.58,.47,.41),.85)
floor=mat('Dark polished brown floor',(.022,.014,.012),.065)
top=mat('Charcoal desktop',(.028,.027,.026),.48)
white=mat('Ivory painted metal',(.72,.72,.68),.29)
chrome=mat('Chrome chair bases',(.48,.52,.54),.2,.8)
shell=mat('Warm grey molded chair',(.085,.082,.075),.43)
rubber=mat('Caster rubber',(.065,.072,.072),.5)
shade=mat('Linen lampshade',(.5,.46,.38),.8)
def box(n,loc,scale,ma,bevel=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=n; o.dimensions=scale; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(ma)
 if bevel: b=o.modifiers.new('Soft edges','BEVEL'); b.width=bevel;b.segments=3; o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def rod(n,a,b,r,ma):
 d=Vector(b)-Vector(a); bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=r,depth=d.length,location=(Vector(a)+Vector(b))/2);o=bpy.context.object;o.name=n;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(ma)
 for p in o.data.polygons:p.use_smooth=True
 return o
box('Reflective floor',(0,0,-.07),(25,25,.14),floor)
box('Back wall',(0,4.5,4),(18,.16,8),wall)
box('Left wall',(-4.7,-2,4),(.16,13,8),wall)
box('Back white skirting',(0,4.37,.12),(9.4,.07,.24),white)
box('Left white skirting',(-4.58,-2,.12),(.07,13,.24),white)
for y in [-2.3,-.1,2.1]:
 for x in [-2.7,0,2.7]:
  box('Thin rectangular desk top',(x,y,1.38),(2.62,.95,.065),top,.012)
  for dx in [-1.19,1.19]:
   for dy in [-.36,.36]:
    rod('Slender desk leg',(x+dx,y+dy,.02),(x+dx,y+dy,1.35),.028,white)
  box('Desk rear rail',(x,y+.34,1.23),(2.4,.035,.12),white,.008)
def chair(x,y,angle=0):
 def tr(v):
  a,b,z=v;return(x+a*math.cos(angle)-b*math.sin(angle),y+a*math.sin(angle)+b*math.cos(angle),z)
 # shell surface runs from seat lip into a tall curved back
 profile=[(-.38,.79),(-.31,.75),(-.12,.735),(.12,.75),(.29,.82),(.35,.98),(.38,1.22),(.4,1.46),(.4,1.53)]
 verts=[];faces=[];N=16
 for j,(yy,zz) in enumerate(profile):
  width=.40 if j<5 else .36
  if j==8:width=.30
  for i in range(N+1):
   u=2*i/N-1
   verts.append(tr((u*width,yy+.035*u*u,zz+(.045 if j<5 else -.035)*u*u)))
 for j in range(len(profile)-1):
  for i in range(N):
   a=j*(N+1)+i;faces.append((a,a+1,a+N+2,a+N+1))
 me=bpy.data.meshes.new('Contoured shell mesh');me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new('One-piece molded swivel chair',me);s.collection.objects.link(o);o.data.materials.append(shell)
 sub=o.modifiers.new('Smooth molded contours','SUBSURF');sub.levels=2
 sol=o.modifiers.new('Shell thickness','SOLIDIFY');sol.thickness=.025
 for p in me.polygons:p.use_smooth=True
 rod('Seat piston',tr((0,0,.19)),tr((0,0,.74)),.045,chrome)
 for k in range(5):
  a=k*math.tau/5; ex=.43*math.cos(a);ey=.43*math.sin(a)
  rod('Five star spoke',tr((0,0,.24)),tr((ex,ey,.16)),.027,chrome)
  rod('Caster fork',tr((ex,ey,.09)),tr((ex,ey,.17)),.026,chrome)
  p=tr((ex,ey,.075)); rod('Twin caster wheel',(p[0]-.047,p[1],p[2]),(p[0]+.047,p[1],p[2]),.065,rubber)
for y in [.58,2.78]:
 for x in [-2.7,0,2.7]:chair(x,y,0)
for x in [-2.7,0,2.7]:chair(x,-3.15,math.pi+.12)
# two tall narrow white cupboards
for x in [-4.02,4.05]:
 y=2.5
 box('White storage cabinet',(x,y,.96),(.91,.48,1.92),white,.02)
 for dx in [-.218,.218]:
  box('Cabinet recessed door',(x+dx,y-.252,.96),(.415,.026,1.79),white,.012)
  box('Raised door center',(x+dx,y-.274,.96),(.34,.02,1.66),white,.006)
for x in [-3.52,4.8]:
 y=3.05
 rod('Lamp slender stem',(x,y,.06),(x,y,2.35),.024,chrome)
 rod('Lamp round base',(x,y,.015),(x,y,.06),.22,chrome)
 bpy.ops.mesh.primitive_cone_add(vertices=48,radius1=.28,radius2=.19,depth=.44,location=(x,y,2.38));o=bpy.context.object;o.name='Tapered fabric floor lamp shade';o.data.materials.append(shade)
 # shade interior
 sol=o.modifiers.new('Shade fabric thickness','SOLIDIFY');sol.thickness=.009

# Reframe the editable layout without altering the initialized camera.
for obj in list(s.objects):
 if obj.type == 'MESH':
  obj.location.x += 1.65
  obj.location.y -= 1.35

def area(n,loc,power,size,color):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.data.color=color;o.rotation_euler=(Vector((0,0,0))-o.location).to_track_quat('-Z','Y').to_euler()
area('Large soft ceiling light',(0,-1,6.5),1600,7,(1,.88,.78))
area('Soft frontal daylight',(-2,-6,5),850,5,(1,.95,.9))
s.world.color=(.24,.24,.24)
s.render.threads_mode='FIXED';s.render.threads=8
s.render.filepath='/app/final.png'
bpy.ops.wm.save_as_mainfile(filepath='/app/scene.blend')
bpy.ops.render.render(write_still=True)
