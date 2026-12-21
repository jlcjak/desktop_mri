import bpy as b, math, mathutils as mu, os,sys
D='/tmp/reel/'
b.ops.wm.read_factory_settings(use_empty=True)
sc=b.context.scene
sc.render.engine='CYCLES'
p=b.context.preferences.addons['cycles'].preferences
p.compute_device_type='OPTIX';p.get_devices()
for d in p.devices:d.use=d.type=='OPTIX'
sc.cycles.device='GPU';sc.cycles.samples=10;sc.cycles.use_denoising=True;sc.cycles.denoiser='OPTIX';sc.cycles.max_bounces=4
sc.render.use_persistent_data=True
sc.render.resolution_x=1320;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.world=b.data.worlds.new('Studio');sc.world.color=(.14,.18,.25)
b.ops.wm.obj_import(filepath=D+'m.obj',global_scale=.01,forward_axis='Y',up_axis='Z')
objs=list(sc.objects)
print('bounds',b.data.objects['Deck'].bound_box[0][:],b.data.objects['Deck'].matrix_world)
def mat(n,col,metal=.5,rough=.3,emit=0):
 m=b.data.materials.new(n);m.use_nodes=True;nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
 for k,v in [('Base Color',(*col,1)),('Metallic',metal),('Roughness',rough),('Emission Color',(*col,1)),('Emission Strength',emit)]:bs.inputs[k].default_value=v
 return m
dark=mat('Gunmetal',(.024,.043,.069),.66,.31);black=mat('Graphite',(.009,.015,.022),.25,.36)
metal=mat('Aluminum',(.38,.47,.56),.82,.26);cer=mat('Porcelain',(.63,.72,.79),.32,.29)
cu=mat('Copper',(.92,.29,.066),.8,.26);g=mat('Teal',(.015,.32,.28),.48,.29)
a=mat('Pilot',(.02,.85,.77),.15,.25,3);amber=mat('Index',(1,.23,.02),.3,.24,1.3)
moving=[];spinning=[]
for o in objs:
 n=o.name
 if n.startswith(('Console cover','Display level','Cover screw','Status window','Cooling slot','Panel button','Water ')):o.hide_render=True;continue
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
 if 'hub' in n or 'liner' in n or 'guide' in n:m=g
 if n=='RF transceiver helix' or 'lead screw' in n or 'jack' in n:m=cu
 if n in ['Glass composite shaft','Index motor hub','Index driven hub','Feed motor hub','Feed driven hub']:
  m=mat('Index shaft',(.48,.6,.74));nt=m.node_tree;nodes=nt.nodes
  tc=nodes.new('ShaderNodeTexCoord');sp=nodes.new('ShaderNodeSeparateXYZ');nt.links.new(tc.outputs['Generated'],sp.inputs[0])
  r=nodes.new('ShaderNodeValToRGB');r.color_ramp.interpolation='CONSTANT'
  for el,k,c in zip(r.color_ramp.elements,[0,.94],[(.07,.19,.22,1),(1,.31,.045,1)]):el.position=k;el.color=c
  nt.links.new(sp.outputs['X'],r.inputs[0]);nt.links.new(r.outputs[0],nodes['Principled BSDF'].inputs['Base Color'])
 o.data.materials[0]=m
 if len(o.data.polygons)<80:
  mod=o.modifiers.new('Soft edge','BEVEL');mod.width=.55;mod.segments=3;mod.limit_method='ANGLE';mod.harden_normals=True
b.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.781));b.context.object.data.materials.append(mat('Slate',(.012,.019,.032),.24,.5))
def aim(o,pos,target=(.18,-1.23,-.15)):
 o.location=pos;o.rotation_euler=(mu.Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
b.ops.object.camera_add();cam=b.context.object;sc.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=5.55;aim(cam,(7,-6.8,4.7))
for pos,power,size,col in [((-3,-4,6),430,4,(.85,.94,1)),((5,-.4,2.1),155,3,(.6,.8,1)),((2,2,4),380,3,(.8,.96,1)),((1,-6,2),160,2,(1,.72,.48)),((-2,1,1.7),150,2,(.2,.6,1))]:
 b.ops.object.light_add(type='AREA');l=b.context.object;aim(l,pos);l.data.energy=power;l.data.size=size;l.data.color=col
b.ops.object.light_add(type='POINT',location=(.31,-.34,.04));l=b.context.object;l.data.color=(1,.38,.1);l.data.energy=2;l.data.shadow_soft_size=.12
def render(i):
 t=max(0,min(i-24,288));j=min(23,t//12);sub=t%12 if t<288 else 12
 f=min(1,max(0,(sub-9)/3));f=f*f*(3-2*f)
 for o in moving:o.location.y=(11.5-min(j+f,23))*.01
 for o in objs:
  if o.name in ["Feed motor hub","Feed driven hub","Feed output","Feed isolator"]:
   h=-(j+f)*math.pi;o.rotation_euler.y=h;o.location.x=.4*math.sin(h);o.location.z=-.4+.4*math.cos(h)
 for o in spinning:o.rotation_euler.y=-(j+min(1,sub/9))*math.pi
 l.data.energy=2.5+5.0*(math.sin(sub/9*math.pi)**2 if sub<9 else 0)
 sc.render.filepath=D+'cam%03d.png'%i;b.ops.render.render(write_still=True)
for i in range(*map(int,sys.argv[sys.argv.index('--')+1:])):render(i)
