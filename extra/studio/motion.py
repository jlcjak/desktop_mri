"""Key the external moving parts from the dynamic solver at video frame times."""
exec(compile(open(view+'machine.py').read(),'machine.py','exec'))
def animate(names,fps=30,seconds=15,case='animation'):
    scr.frame_start=1;scr.frame_end=fps*seconds
    arms={}
    for k in ('shaft','drive','barrel'):
        a=bpy.data.objects.new(k.title()+' rotation',None)
        scr.collection.objects.link(a)
        a.empty_display_type='ARROWS'
        a.empty_display_size=.014
        a.rotation_mode='XYZ'
        arms[k]=a
    for name,m in names.items():
        ob=bpy.data.objects[name]
        arm=arms.get(ob.get('motion'))
        if arm is not None:
            ob.parent=arm;ob.matrix_parent_inverse=Matrix.Identity(4)
            ob.matrix_basis=m
    for frame in range(1,fps*seconds+2):
        theta=travel((frame-1)/fps)
        for k,ob in arms.items():
            ob.rotation_euler.x=theta[k]
            ob.keyframe_insert(data_path='rotation_euler',index=0,frame=frame,group='Calculated angle')
    scr.frame_set(1)
    bpy.context.view_layer.update()
    errors={}
    for frame in range(1,fps*seconds+2,7):
        scr.frame_set(frame)
        theta=travel((frame-1)/fps)
        for name,m in names.items():
            ob=bpy.data.objects[name]
            k=ob.get('motion');key=ob.get('ref')
            if k not in theta:continue
            val=Matrix.Rotation(theta[k],4,'X')@m
            err=max(abs(v)for row in (ob.matrix_world-val)for v in row)
            errors[key]=max(errors.get(key,0.),err)
        for key in ['FRONT','G1','G2','L1','MOTOR','CTRL','REAR','PLY','PAN1','PAN2','PAN3','PAN4','M17','M62']:
            ob=next(o for o in scr.objects if o.get('ref')==key)
            err=max(abs(v)for row in (ob.matrix_world-names[ob.name])for v in row)
            if err>1e-6:raise ValueError((key,err))
    assert max(errors.values())<.00001
    (engineering/(case+'-matrices.json')).write_text(json.dumps({'maximum_absolute_matrix_errors':errors,
        'checked_every_nth_frame':7,'frames':fps*seconds,'fps':fps,'source':'movement.npz'},indent=2)+'\n')
    scr.frame_set(1)
    return arms

def side(width=1416,height=1180,samples=42):
    M,r,starts=make_rig(True,True)
    cam=view_from((215,-1100,270),(0,0,-28.6),430.)
    settings(width,height,samples)
    scr.view_settings.look='AgX - Medium High Contrast'
    scr.view_settings.exposure=-.14
    arms=animate(starts)
    return M,r,arms,cam

def snapshot(name):
    q=scr.render.filepath
    scr.render.filepath='//output/'
    path=studio/(name+'.blend')
    bpy.data.libraries.write(str(path),{scr},fake_user=True,compress=True)
    scr.render.filepath=q
    return [str(path),path.stat().st_size]
def chunk(label,start,stop,step=1,force=False):
    import time
    p=cache/label
    p.mkdir(parents=True,exist_ok=True)
    t0=time.monotonic()
    files=[]
    for i in range(start,stop,step):
        dst=p/f'f{i:04d}.png'
        if dst.is_file() and dst.stat().st_size>=5000 and not force:continue
        scr.frame_set(i+1)
        render(dst)
        files.append(i)
    return dict(count=len(files),seconds=round(time.monotonic()-t0,3),start=start,stop=stop,
                path=str(p),dimensions=[scr.render.resolution_x,scr.render.resolution_y])
