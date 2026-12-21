import bpy as b, math, mathutils as mu, os,sys
D='/tmp/reel/'
b.ops.wm.read_factory_settings(use_empty=True)
sc=b.context.scene
sc.render.engine='CYCLES'
p=b.context.preferences.addons['cycles'].preferences
p.compute_device_type='OPTIX';p.get_devices()
for d in p.devices:d.use=d.type=='OPTIX'
sc.cycles.device='GPU';sc.cycles.samples=8;sc.cycles.use_denoising=True;sc.cycles.denoiser='OPTIX';sc.cycles.max_bounces=4
sc.render.use_persistent_data=True
sc.render.resolution_x=1320;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.world=b.data.worlds.new('Studio');sc.world.color=(.7,.74,.78)
b.ops.wm.obj_import(filepath=D+'m.obj',global_scale=.01,forward_axis='Y',up_axis='Z')
objs=list(sc.objects)
print('bounds',b.data.objects['Deck'].bound_box[0][:],b.data.objects['Deck'].matrix_world)
def mat(n,col,metal=.5,rough=.3,emit=0):
 m=b.data.materials.new(n);m.use_nodes=True;nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
 for k,v in [('Base Color',(*col,1)),('Metallic',metal),('Roughness',rough),('Emission Color',(*col,1)),('Emission Strength',emit)]:bs.inputs[k].default_value=v
 return m
dark=mat('Gunmetal',(.061,.103,.155),.18,.63);black=mat('Graphite',(.028,.046,.062),.12,.65)
metal=mat('Aluminum',(.49,.54,.59),.42,.51);cer=mat('Porcelain',(.75,.77,.74),.1,.62)
cu=mat('Copper',(.74,.30,.103),.43,.47);g=mat('Teal',(.068,.27,.285),.14,.6)
a=mat('Pilot',(.64,.64,.62),.15,.25,0);amber=mat('Index',(.84,.34,.082),.14,.52,0)
moving=[];spinning=[]
for o in objs:
 n=o.name
 if n.startswith(("Water ","Display level","Cooling slot","Panel button")):o.hide_render=True;continue
 if n.startswith(('Moving table','Slide','Nut carrier','Feed nut','Index','Rotary','Spindle','Angle code','Encoder','Optical','Sealed','Quick change','Tail cap','Glass')):moving.append(o)
 if n.startswith(('Index tick','Index output','Index motor hub','Index driven','Index isolator','Angle code','Sealed','Quick change','Tail cap','Glass')):spinning.append(o)
 col=o.data.materials[0].diffuse_color
 m=metal if col[0]>.24 else dark
 if col[0]>.7:m=cer
 if col[1]>col[0]*2:m=g if col[1]>.15 else dark
 if col[0]>2*col[1]:m=cu
 if 'housing' in n or 'module' in n or 'slot' in n or 'Angle code' in n:m=black
 if 'magnet pack' in n or 'pole shoe' in n or 'rail' in n:m=metal
 if 'tick' in n or 'Travel sensor' in n:m=amber
 if 'Optical' in n or 'header' in n:m=a
 if 'guide rail' in n:m=metal
 if 'hub' in n or 'liner' in n or 'guide' in n:m=g
 if n=='RF transceiver helix' or 'lead screw' in n or 'jack' in n:m=cu
 if n in ['Glass composite shaft','Index motor hub','Index driven hub','Feed motor hub','Feed driven hub']:
  m=mat('Index shaft',(.48,.6,.74),.25,.5);nt=m.node_tree;nodes=nt.nodes
  tc=nodes.new('ShaderNodeTexCoord');sp=nodes.new('ShaderNodeSeparateXYZ');nt.links.new(tc.outputs['Generated'],sp.inputs[0])
  r=nodes.new('ShaderNodeValToRGB');r.color_ramp.interpolation='CONSTANT'
  for el,k,c in zip(r.color_ramp.elements,[0,.96],[(.04,.175,.196,1),(.98,.44,.10,1)]):el.position=k;el.color=c
  nt.links.new(sp.outputs['X'],r.inputs[0]);nt.links.new(r.outputs[0],nodes['Principled BSDF'].inputs['Base Color'])
 if 'readout gradient' in n or 'slice gradient' in n:m=g
 if 'rotor housing' in n:m=dark
 o.data.materials[0]=m
 if len(o.data.polygons)<80:
  mod=o.modifiers.new('Soft edge','BEVEL');mod.width=.85;mod.segments=3;mod.limit_method='ANGLE';mod.harden_normals=True
b.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.781));b.context.object.data.materials.append(mat('Stone',(.6,.61,.6),0,.92,.16))
floor=b.context.object.data.materials[0].node_tree;geo=floor.nodes.new("ShaderNodeNewGeometry");axis=floor.nodes.new("ShaderNodeSeparateXYZ");fade=floor.nodes.new("ShaderNodeMapRange");fade.inputs[1].default_value=1.2;fade.inputs[2].default_value=7;fade.inputs[3].default_value=.06;fade.inputs[4].default_value=1.02;floor.links.new(geo.outputs["Position"],axis.inputs[0]);floor.links.new(axis.outputs[0],fade.inputs[0]);floor.links.new(fade.outputs[0],floor.nodes["Principled BSDF"].inputs["Emission Strength"])
def aim(o,pos,target=(0,-1.5,-.17)):
 o.location=pos;o.rotation_euler=(mu.Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
b.ops.object.camera_add();cam=b.context.object;sc.camera=cam;cam.data.type='ORTHO'
for pos,power,size in [((-4,-3,6),520,5),((3,1,4),260,4),((-3,2,1.3),80,3)]:
 b.ops.object.light_add(type='AREA');l=b.context.object;aim(l,pos);l.data.energy=power;l.data.size=size
# Render the pitch of the feed screw and the witness lines on the couplings.
for o in objs:
 if o.name.startswith('Screw detail'):o.hide_render=True
 if o.name=='Axial lead screw':
  m=mat('Threaded bronze',(.7,.32,.11),.35,.49);o.data.materials[0]=m
  nt=m.node_tree;new=nt.nodes.new;link=nt.links.new
  coord=new('ShaderNodeTexCoord');sep=new('ShaderNodeSeparateXYZ');link(coord.outputs['Object'],sep.inputs[0])
  def mathnode(op,u,v):
   n=new('ShaderNodeMath');n.operation=op
   for k,x in enumerate((u,v)):
    if isinstance(x,(int,float)):n.inputs[k].default_value=x
    else:link(x,n.inputs[k])
   return n.outputs[0]
  theta=mathnode('ARCTAN2',mathnode('ADD',sep.outputs[2],40),sep.outputs[0])
  thread=mathnode('SINE',mathnode('ADD',mathnode('MULTIPLY',sep.outputs[1],math.pi),theta),0)
  bump=new('ShaderNodeBump');bump.inputs['Distance'].default_value=.002;bump.inputs['Strength'].default_value=.75
  link(thread,bump.inputs['Height']);link(bump.outputs['Normal'],nt.nodes['Principled BSDF'].inputs['Normal'])
  ramp=new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(.17,.115,.065,1);ramp.color_ramp.elements[1].color=(.76,.54,.28,1)
  link(mathnode('MULTIPLY',mathnode('ADD',thread,1),.5),ramp.inputs[0]);link(ramp.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color'])
 if o.name.startswith('Index tick'):o.data.materials[0]=cer if o.name!='Index tick 0' else amber
for o in objs:
 if o.name in ['Index motor hub','Index driven hub','Feed motor hub','Feed driven hub']:
  ramp=next(n for n in o.data.materials[0].node_tree.nodes if n.type=='VALTORGB').color_ramp
  ramp.elements.new(.085).color=(.04,.175,.196,1);ramp.elements[0].color=(.73,.82,.8,1)
  ramp.elements.new(.49).color=(.73,.82,.8,1);ramp.elements.new(.57).color=(.04,.175,.196,1)
def render(i):
 t=min(288,max(0,i-12));j=min(23,t//12);sub=t%12 if t<288 else 12
 f=min(1,max(0,(sub-8)/4));f=f*f*(3-2*f)
 feed=min(j+f,23)
 if i>=300:
  q=min(1,(i-300)/56);feed=23*(1-q*q*(3-2*q))
 for o in moving:o.location.y=(11.5-feed)*.01
 for o in objs:
  if o.name in ["Feed motor hub","Feed driven hub","Feed output","Feed isolator","Axial lead screw"]:
   h=feed*math.pi;o.rotation_euler.y=h;o.location.x=.4*math.sin(h);o.location.z=-.4+.4*math.cos(h)
 for o in spinning:o.rotation_euler.y=-(j+min(1,sub/9))*math.pi
 sc.render.filepath=D+'profile%03d.png'%i;b.ops.render.render(write_still=True)
cam.data.ortho_scale=4.72
target=mu.Vector((.36,-1.32,-.095))
aim(cam,target+mu.Vector((-8,0,8*math.tan(math.radians(12.5)))),target)
for i in range(*map(int,sys.argv[sys.argv.index('--')+1:])):render(i)
