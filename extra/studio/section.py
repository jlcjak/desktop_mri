"""Photographic cutaway. Caps on clipping planes belong to the render alone.
The intact hardware library and all linked design files remain unchanged.
"""
exec(compile(open(view+'motion.py').read(),'motion.py','exec'))
def section(o,plane=-9.,solid=True):
    # Local plane in mm located by the world axis. For one shot, cull all
    # triangles in front of this plane. Flat fill differentiates section faces.
    if o.type!='MESH':return
    inv=o.matrix_world.inverted()
    v=inv@Vector((0.,plane*.001,0.))
    norm=inv.to_3x3()@Vector((0,1,0))
    coord=[(Vector(p)-v).dot(norm) for p in o.bound_box]
    if min(coord)>=0:return
    if max(coord)<=0:
        o.hide_render=True
        return
    m=o.data.copy();o.data=m
    bm=bmesh.new();bm.from_mesh(m)
    cut=bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
        plane_co=v,plane_no=norm,dist=.00000001,clear_inner=True)
    ed=[e for e in cut['geom_cut'] if isinstance(e,bmesh.types.BMEdge) and e.is_valid and e.is_boundary]
    if solid and ed:
        fill=bmesh.ops.holes_fill(bm,edges=ed,sides=0)
        bm.normal_update()
        for f in fill['faces']:
            if f.normal.dot(norm)>0:f.normal_flip()
            f.smooth=False
            for e in f.edges:e.smooth=False
            f.material_index=0
    bm.to_mesh(m);bm.free();m.update()

def cutshader(o,plane):
    # A stationary viewing plane clips moving surfaces in world space.
    o.data=o.data.copy()
    for i,base in enumerate(list(o.data.materials)):
        m=base.copy();o.data.materials[i]=m
        p,add,link=tex(m)
        g=add('NewGeometry',(-900,500))
        y=add('SeparateXYZ',(-600,500));link(g.outputs["Position"],y.inputs[0])
        q=add('Math',(-360,500));q.operation='LESS_THAN';q.inputs[1].default_value=plane*.001;link(y.outputs[1],q.inputs[0])
        a=add('BsdfTransparent',(0,430))
        b=add('MixShader',(300,330));link(q.outputs[0],b.inputs[0]);link(p.outputs[0],b.inputs[1]);link(a.outputs[0],b.inputs[2])
        link(b.outputs[0],m.node_tree.nodes['Material Output'].inputs[0])
def inside(mode=0,width=1024,height=576,samples=12,frame=38,angle=-188,el=222,distance=252,offset=-42):
    M,r,starts=make_rig(False,True,-108.02)
    # Reveal the front half of each carrier between two adjacent magnet pockets.
    # The complete gradient plate on the observer's side is omitted for viewing.
    for ref,objs in r.items():
        row=byRef[ref]
        group=row['group']
        for o in objs:
            if group.startswith('ring') or group in ('spacers','studs'):section(o,-9)
            if ref=='G2':o.hide_render=True
            if ref in ['BRIDGE','FRONT','REAR'] and mode not in [2,3]:
                section(o,-27)
            if ref=='G1':
                for i,m in enumerate(list(o.data.materials)):
                    if 'photoimageable' in m.name:
                        o.data.materials[i]=mask('115646',.30)
            if mode and ref=='FORMER':section(o,-1.)
            if mode and ref=='L1':section(o,-10.65)
            if mode and ref in ['TUBE','INSERT1','INSERT2']:cutshader(o,-1.7)
    for o in list(scr.objects):
        if o.get('ref')=='G2 lead' or o.get('ref') in ('TANK','SEND') and mode:o.hide_render=True
    if mode:
        exec(compile(open(view+'plant.py').read(),'plant.py','exec'),globals())
        obj,_=optical();obj['ref']='Specimen';obj['motion']='barrel';obj['part']='optical'
        obj.rotation_euler.x=-1.50
        bpy.context.view_layer.update()
        starts[obj.name]=obj.matrix_world.copy()
    area("Bore fill",(8,-94,32),(0,0,0),.21,86,68,(.96,.97,1.))
    settings(width,height,samples)
    # Grazing rays can cross both walls and the bevels of the split shell.
    # A short path limit would draw opaque seams across the exposed sample.
    scr.cycles.transparent_max_bounces=40
    scr.view_settings.exposure=-.08
    scr.render.use_border=False
    cam=view_from((angle,-1000,el),(offset,0,-8.),distance)
    pose(starts,frame/30.)
    bpy.context.view_layer.update()
    return M,r,starts,cam
def arc(cam,t):
    # Timing independent of the stepper. Changing only the observing camera.
    anchors=[
        (0.0, -42., 0., -238., 233., 267.),
        (0.65,-42., 0., -238., 233., 267.),
        (3.4, -101.,-3.,-360., 225., 149.),
        (4.6, -101.,-3.,-360., 225., 149.),
        (7.5, -4.,  0.,-210., 160., 117.),
        (10.4, 1.,  0., 132., 141., 83.),
        (11.8, 1.,  0., 132., 141., 83.),
        (14.63,-42., 0.,-238.,233., 267.),
        (15.00,-42., 0.,-238.,233., 267.)]
    z=anchors[-1]
    for a,b in zip(anchors,anchors[1:]):
        if t>=a[0] and t<=b[0]+1e-6:
            u=(t-a[0])/(b[0]-a[0])
            f=u*u*u*(10-15*u+6*u*u)
            z=[x*(1-f)+y*f for x,y in zip(a,b)]
            break
    _,target,height,az,elev,span=z
    cam.location=mm((target+az,-1000.,height+elev))
    orient(cam,(target,0,height))
    cam.data.ortho_scale=span*.001
def motion_shot(width=1920,height=1080,samples=26):
    M,r,starts,cam=inside(1,width,height,samples,frame=0)
    arms=animate(starts,case='cutaway')
    for i in range(451):
        arc(cam,i/30)
        cam.keyframe_insert(data_path='location',frame=i+1)
        cam.keyframe_insert(data_path='rotation_euler',frame=i+1)
        cam.data.keyframe_insert(data_path='ortho_scale',frame=i+1)
    scr.frame_set(1)
    return cam,arms

