"""Material and photographic setup for the project presentation.
Only render finishes and light rigs. All part meshes come from source CAD.
"""
exec(compile(open(view+'assets.py').read(),'assets.py','exec'))
import bmesh
from math import sin,cos,pi,radians
def reset():
    for o in list(bpy.data.objects):
        if not o.get('source'):bpy.data.objects.remove(o,do_unlink=True)
    for c in list(bpy.data.collections):bpy.data.collections.remove(c)
    for mesh in list(bpy.data.meshes):
        if not mesh.users:bpy.data.meshes.remove(mesh)
    for m in list(bpy.data.materials):
        if not m.users:bpy.data.materials.remove(m)
    for curve in list(bpy.data.curves):
        if not curve.users:bpy.data.curves.remove(curve)
    for data in (bpy.data.lights,bpy.data.cameras):
        for x in list(data):
            if not x.users:data.remove(x)
    for w in list(bpy.data.worlds):
        if not w.users:bpy.data.worlds.remove(w)

def srgb(a):
    if not isinstance(a,str):return a
    trip=[int(a[i:i+2],16)/255 for i in [0,2,4]]
    return tuple(x/12.92 if x<.04045 else ((x+.055)/1.055)**2.4 for x in trip)+(1.,)

def mkmat(name,color,rough=.52,metal=0.,coat=0.,emission=None,shine=.31):
    m=bpy.data.materials.new('F / '+name)
    m.use_nodes=True;m.diffuse_color=srgb(color)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=srgb(color)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.31
    p.inputs['Specular IOR Level'].default_value=shine
    if emission:
        c,intensity=emission
        p.inputs['Emission Color'].default_value=srgb(c)
        p.inputs['Emission Strength'].default_value=intensity
    return m

def tex(m):
    n=m.node_tree.nodes;w=m.node_tree.links
    def add(t,pos=(0,0)):
        v=n.new('ShaderNode'+t);v.location=pos;return v
    def link(a,b):w.new(a,b)
    return n['Principled BSDF'],add,link
def relief(m,socket,depth=.00003,amount=.25):
    p,add,link=tex(m)
    bump=add('Bump',(-320,-360))
    bump.inputs['Strength'].default_value=amount
    bump.inputs['Distance'].default_value=depth
    link(socket,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
def diffuse_noise(m,scale,dist,strength):
    p,add,link=tex(m)
    a=add('TexCoord',(-970,0));n=add('TexNoise',(-640,0))
    n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=2.
    link(a.outputs["Object"],n.inputs[0]);relief(m,n.outputs[0],dist,strength)
    return m
def polymer(name,color):
    m=mkmat(name,color,.57,shine=.29)
    p,add,link=tex(m)
    a=add('TexCoord',(-1070,-260))
    wave=add('TexWave',(-780,-350));wave.wave_type='BANDS';wave.bands_direction='Z';wave.wave_profile='SIN'
    # Object coordinates are metres. Spacing 200 microns.
    wave.inputs['Scale'].default_value=2*pi/20./.00020
    wave.inputs['Distortion'].default_value=.033
    wave.inputs['Detail Scale'].default_value=.085
    link(a.outputs["Object"],wave.inputs['Vector'])
    fine=add('TexNoise',(-807,40))
    fine.inputs['Scale'].default_value=4230.;fine.inputs['Detail'].default_value=1.5
    link(a.outputs["Object"],fine.inputs[0])
    mx=add('MixRGB',(-550,-280));mx.blend_type='MIX';mx.inputs[0].default_value=.41
    link(wave.outputs[0],mx.inputs[1]);link(fine.outputs[0],mx.inputs[2])
    relief(m,mx.outputs[0],.000028,.21)
    return m
def plywood():
    m=mkmat('Birch, sealed','C9976A',.54)
    p,add,link=tex(m)
    v=add('TexCoord',(-1450,-340));q=add('VectorMath',(-1240,-60));q.operation='MULTIPLY'
    q.inputs[1].default_value=(105.,51.,6.)
    link(v.outputs['Object'],q.inputs[0])
    n=add('TexNoise',(-1020,-30));n.inputs['Scale'].default_value=1.
    n.inputs['Detail'].default_value=6.;n.inputs['Roughness'].default_value=.62
    n.inputs['Distortion'].default_value=.66;link(q.outputs[0],n.inputs[0])
    color=add('ValToRGB',(-760,-75));color.color_ramp.elements[0].color=srgb('B5784B')
    color.color_ramp.elements[1].color=srgb('F2DAAE');color.color_ramp.elements.new(.44).color=srgb('DCB37D')
    link(n.outputs[0],color.inputs[0])
    wave=add('TexWave',(-1140,-492));wave.wave_type='BANDS';wave.bands_direction='Y'
    wave.inputs['Scale'].default_value=2*pi/20./.00145
    link(v.outputs['Object'],wave.inputs[0])
    rim=add('ValToRGB',(-874,-567));rim.color_ramp.elements[0].color=srgb('A6724B')
    rim.color_ramp.elements[1].color=srgb('E4BD8C');rim.color_ramp.elements[0].position=.15;rim.color_ramp.elements[1].position=.37
    link(wave.outputs[0],rim.inputs[0])
    a=add('SeparateXYZ',(-950,-840));link(v.outputs['Normal'],a.inputs[0])
    b=add('Math',(-720,-833));b.operation='ABSOLUTE';link(a.outputs[1],b.inputs[0])
    mx=add('MixRGB',(-405,70));link(b.outputs[0],mx.inputs[0]);link(rim.outputs[0],mx.inputs[1]);link(color.outputs[0],mx.inputs[2])
    link(mx.outputs[0],p.inputs['Base Color']);relief(m,n.outputs[0],.00006,.12)
    return m
def mask(green,alpha=.56):
    # A thin, partially transparent colour film with a green cast over the copper.
    m=mkmat('Liquid photoimageable mask',green,.51,shine=.23)
    n=m.node_tree.nodes
    p,add,link=tex(m)
    t=add('BsdfTransparent',(0,220));t.inputs[0].default_value=srgb('89CBB0')
    v=add('MixShader',(300,100));v.inputs[0].default_value=alpha
    link(t.outputs[0],v.inputs[1]);link(p.outputs[0],v.inputs[2])
    link(v.outputs[0],n['Material Output'].inputs[0])
    return m
def palette():
    M={
        'teal':polymer('Forest PETG','18594F'),
        'foam':polymer('Ivory PETG','E8E8DE'),
        'birch':plywood(),
        'wire':mkmat('Enamel','BD632D',.31,.53,.18),
        'brass':mkmat('Brass','CB9A53',.39,.7),
        'silver':diffuse_noise(mkmat('Brushed alloy','A3AEB1',.41,.63),2200,.000004,.08),
        'steel':mkmat('Stamping','666F79',.46,.63),
        'nickel':mkmat('Nickel','A6B4BF',.3,.77),
        'case':mkmat('Winding case','244457',.56),
        'socket':mkmat('Socket','E9E9DF',.42),
        'nylon':mkmat('Nylon fastener','D8DDD5',.44),
        'block':mkmat('Terminal','347689',.46),
        'pcb':mkmat('PCB base','123F33',.61),
        'trace':mkmat('Board copper','D39647',.49,.62),
        'mask':mask('0B603F',.64),'plate':mask('13584A',.38),
        'tin':mkmat('Lead free solder','B9C1BF',.35,.72),
        'black':mkmat('Case epoxy','1E2528',.59),
        'gold':mkmat('Pins','D3A449',.3,.72),
        'chalk':mkmat('Legend','EFEEE4',.51),
        'jade':mkmat('Green cloth sleeve','21483F',.7),
        'charcoal':mkmat('Cable black','293238',.61),
        'sienna':mkmat('Copper tails','A85E31',.34,.42),
        'signal':mkmat('Index tape','E8984B',.48),
        'light':mkmat('Indicator','93E977',.29,emission=('AFF460',1.8)),
        'table':mkmat('Studio floor','E4E5DF',.81,shine=.2)
    }
    return M

def material(o,i,original,M):
    part=o['part']
    if part in ('console','gradient'):
        n=o.name
        ref=o.get('ref')
        if not ref:
            if '_PCB' in n:k='pcb'
            elif '_copper' in n:k='trace'
            elif '_pad' in n:k='tin'
            elif '_via' in n:k='tin'
            elif '_silkscreen' in n:k='chalk'
            elif '_soldermask' in n:k='plate' if part=='gradient' else 'mask'
            else:return original
            return M[k]
        if part=='gradient' or ref in ('J3','J4','J5'):return M['socket' if i==0 else 'tin']
        if ref=='J6':return M['block' if i==0 else 'tin']
        if ref=='D2' and i==0:return M['light']
        if original.name.startswith('BP enig'):return M['gold']
        if original.name.startswith('BP tin'):return M['tin']
        if original.name.startswith('BP ic'):return M['black']
        if original.name.startswith('BP shield'):return M['silver']
        return original
    return M[{'base':'birch','stand':'foam','motor_plate':'foam',
              'rotor':'teal','caddy':'foam','drive':'teal','former':'foam',
              'carrier_centre':'foam','carrier_end':'foam','bridge_sleeve':'teal',
              'middle_spacer':'teal','outer_spacer':'teal','retainer':'teal','cap':'teal',
              'rf_guard':'teal','board_post':'teal','core_cube':'nickel',
              'tie_rod':'brass','m4_nut':'brass','washer':'brass','wood_screw':'brass',
              'nylon_12':'nylon','nylon_20':'nylon','m3_nut':'nylon',
              'solenoid':'wire','stepper':['case','silver','steel'][min(2,i)],'spindle':'brass',
              'fit_tile':'foam','fit_plug':'teal','loading_mask':'teal'}[part]]
def smooth(data):
    # Merge coincident triangle seams in a render-only copy and preserve hard edges.
    bm=bmesh.new();bm.from_mesh(data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00000012)
    for e in bm.edges:
        e.smooth=e.is_manifold and e.calc_face_angle(1.0)<.58
    for f in bm.faces:f.smooth=True
    bm.to_mesh(data);bm.free();data.update()
def decorate(o,M):
    data=o.data
    for i,origin in enumerate(list(data.materials)):
        data.materials[i]=material(o,i,origin,M)
    if o['part'] not in ['gradient','console']:smooth(data)
    return data
def make_ref(proto,rr,data,collection):
    o=bpy.data.objects.new(rr['ref']+' • '+proto.name,data)
    o['ref']=rr['ref'];o['part']=rr['file'];o['assembly']=rr['group']
    if proto.get("ref"):o['component']=proto['ref']
    o['motion']=rr['motion']
    o.matrix_world=matrix(rr['cad'])
    if rr['file'] not in ('console','gradient','solenoid'):
        b=o.modifiers.new(name='Highlight edge',type='BEVEL')
        b.width={'core_cube':.00021,'tie_rod':.000045,'stepper':.000075,
                 'spindle':.000060,'wood_screw':.000042,'base':.00026}.get(rr['file'],.00015)
        b.segments=3;b.limit_method='ANGLE';b.angle_limit=radians(37)
        b.use_clamp_overlap=True;b.harden_normals=True
        s=o.modifiers.new(name='Broad planes',type='WEIGHTED_NORMAL');s.keep_sharp=True
    collection.objects.link(o)
    return o
def create_assets(rows,M):
    cache_geo={};assembled=defaultdict(list);groups={}
    for rr in rows:
        key=rr['file']
        if key not in source:raise KeyError(key)
        group=rr['group']
        if group not in groups:
            layer=bpy.data.collections.new(group)
            scr.collection.children.link(layer)
            groups[group]=layer
        for proto in source[key]:
            if proto.name not in cache_geo:
                tmp=proto.copy();tmp.data=proto.data.copy()
                cache_geo[proto.name]=decorate(tmp,M)
                bpy.data.objects.remove(tmp,do_unlink=True)
            o=make_ref(proto,rr,cache_geo[proto.name],groups[group])
            assembled[rr['ref']].append(o)
    return assembled

def orient(o,point,up='Y'):
    o.rotation_euler=(mm(point)-o.location).to_track_quat('-Z',up).to_euler()
def view_from(pos,centre,span):
    cam=bpy.data.cameras.new('Fixed lens')
    camera=bpy.data.objects.new('Camera',cam)
    scr.collection.objects.link(camera)
    camera.location=mm(pos)
    orient(camera,centre)
    cam.type='ORTHO';cam.ortho_scale=span*.001
    cam.clip_start=.0008;cam.clip_end=90
    scr.camera=camera
    return camera

def area(name,pos,position,energy,w,h,temperature):
    lamp=bpy.data.lights.new(name,'AREA');lamp.shape='RECTANGLE'
    lamp.energy=energy;lamp.size=w*.001;lamp.size_y=h*.001
    lamp.color=temperature
    o=bpy.data.objects.new(name,lamp);scr.collection.objects.link(o)
    o.location=mm(pos);orient(o,position)
    return o
def floor(z,mat):
    mesh=bpy.data.meshes.new('Paper')
    mesh.from_pydata([(-10,-10,z*.001),(10,-10,z*.001),(10,10,z*.001),(-10,10,z*.001)],[],[(0,1,2,3)])
    mesh.materials.append(mat)
    floor=bpy.data.objects.new('Matte table',mesh);scr.collection.objects.link(floor)
    return floor
def light_setup(M,table=-108.02,dark=False):
    if table is not None:floor(table,M['table'])
    w=bpy.data.worlds.new("Ambient")
    scr.world=w;w.use_nodes=True
    n=w.node_tree.nodes['Background'];n.inputs[0].default_value=(.85,.94,1.,1.)
    n.inputs[1].default_value=.39 if not dark else .13
    area("Large key",(-325,-315,490),(0,0,0),5.0,485,398,(1.,.945,.84))
    area("Broad fill",(312,-198,250),(18,0,5),2.7,398,370,(.805,.918,1.))
    area("Strip",(-43,286,221),(0,0,-13),3.65,455,139,(1.,.97,.91))
def settings(w=1000,h=800,samples=20,transparent=False):
    scr.render.engine='CYCLES';scr.cycles.device='GPU'
    scr.cycles.samples=samples;scr.cycles.use_denoising=True
    scr.cycles.use_adaptive_sampling=True;scr.cycles.adaptive_threshold=.015
    scr.cycles.adaptive_min_samples=min(samples,8)
    scr.cycles.max_bounces=6;scr.cycles.diffuse_bounces=3;scr.cycles.glossy_bounces=3
    scr.cycles.transparent_max_bounces=8;scr.cycles.sample_clamp_indirect=7
    scr.cycles.seed=1804;scr.cycles.use_animated_seed=False
    scr.render.film_transparent=transparent
    scr.render.resolution_percentage=100
    scr.render.resolution_x=w;scr.render.resolution_y=h
    scr.render.image_settings.file_format='PNG'
    scr.render.image_settings.color_mode='RGBA' if transparent else 'RGB'
    scr.render.image_settings.color_depth='8';scr.render.image_settings.compression=18
    scr.render.fps=30
    scr.render.use_persistent_data=True
    scr.render.use_motion_blur=False
    scr.view_settings.view_transform='AgX'
    scr.view_settings.look='AgX - Medium High Contrast'
    scr.view_settings.exposure=-.25
    scr.render.use_file_extension=True
    scr.render.dither_intensity=.5
    scr.render.image_settings.color_management='FOLLOW_SCENE'
def render(fname):
    dst=Path(fname)
    dst.parent.mkdir(exist_ok=True,parents=True)
    scr.render.filepath=str(dst)
    bpy.ops.render.render(write_still=True)
    return str(dst)

