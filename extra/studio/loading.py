"""Manual loading exploded view and powered indexing, in two distinct phases.
Loading uses a smooth display trajectory. Hands, wrapping and restraints are
left out to show the fit. From second 9 the index follows the solved motion.
"""
exec(compile(open(view+'motion.py').read(),'motion.py','exec'))
exec(compile(open(view+'plant.py').read(),'plant.py','exec'))
def ease(t,start,end):
    v=max(0.,min(1.,(t-start)/(end-start)))
    return v*v*v*(10+v*(6*v-15))
def manual(t):
    x=136.*(1-ease(t,3.8,7.36))
    rise=31.*(1-ease(t,2.14,3.70))
    lateral=17.*(1-ease(t,1.58,2.96))
    petal=12.*(1-ease(t,.54,1.95))
    grip=23.*(1-ease(t,7.48,8.80))
    return {'INSERT1':(x,lateral,rise),'INSERT2':(x,0,0),'LEAF':(x,0,petal),'CAP':(x+grip,0,0)}
def rails(cam,t):
    # target, camera direction, horizontal frame in millimetres
    path=[
       (0.,(136,0,11),(148,-629,835),49),
       (.52,(136,0,11),(148,-629,835),49),
       (2.06,(136,0,11),(186,-740,625),114),
       (3.74,(138,0,5),(414,-873,413),242),
       (7.4,(58,0,-1),(698,-835,348),144),
       (8.9,(55,0,0),(829,-706,241),112),
       (9.83,(55,0,0),(829,-706,241),112),
       (13.80,(0,0,-35),(422,-1000,373),495),
       (15,(0,0,-35),(422,-1000,373),495)]
    for (a,ta,pa,wa),(b,tb,pb,wb) in zip(path,path[1:]):
        if t>=a and t<=b+1.e-6:
            u=ease(t,a,b)
            target=Vector(ta).lerp(Vector(tb),u)
            cam.location=mm(target+Vector(pa).lerp(Vector(pb),u))
            span=wa*(1-u)+wb*u
            cam.data.ortho_scale=span*.001
            # A long lens near the sample. Fade the macro focus into deep
            # focus as the entire instrument enters the frame.
            cam.data.type='PERSP'
            cam.data.lens=cam.data.sensor_width*(Vector(pa).lerp(Vector(pb),u)).length/span
            cam.data.dof.use_dof=True
            cam.data.dof.focus_distance=(cam.location-mm(target)).length
            cam.data.dof.aperture_fstop=40.+45.*ease(t,1.3,4.)+85.*ease(t,4.,7.)
            orient(cam,target)
            return
def load_setup():
    M,r,starts=make_rig(True,True)
    leaf,coords=optical();leaf['motion']='barrel';leaf['ref']='LEAF';leaf['part']='optical'
    r['LEAF']=[leaf];starts[leaf.name]=Matrix.Identity(4)
    assert 7.9-np.max(np.hypot(coords[:,1],coords[:,2]))*1e3>.1
    cam=view_from((240,-550,640),(120,0,0),120)
    area('Soft reflection',(117,134,85),(118,0,17),.20,174,90,(.93,.995,.98))
    return M,r,starts,cam
def load_pose(starts,cam,t):
    theta=travel(max(0.,t-9.))
    coords=manual(t)
    for name,q in starts.items():
        ob=bpy.data.objects[name]
        motion=ob.get('motion')
        if motion not in theta:continue
        ref=ob.get('ref')
        offs=Matrix.Translation(mm(coords.get(ref,(0.,0.,0.))))
        ob.matrix_world=Matrix.Rotation(theta[motion],4,'X')@offs@q
    rails(cam,t)
def loading(width=1920,height=1080,n=28):
    M,r,starts,cam=load_setup()
    settings(width,height,n)
    scr.frame_start=1;scr.frame_end=450
    moving=[bpy.data.objects[name]for name in starts if bpy.data.objects[name].get('motion')in ('shaft','drive','barrel')]
    for o in moving:o.rotation_mode='QUATERNION'
    for i in range(451):
        load_pose(starts,cam,i/30)
        for o in moving:
            for prop in ['location','rotation_quaternion']:o.keyframe_insert(data_path=prop,frame=i+1)
        cam.keyframe_insert(data_path='location',frame=i+1)
        cam.keyframe_insert(data_path='rotation_euler',frame=i+1)
        for opt in ['ortho_scale','lens','dof.focus_distance','dof.aperture_fstop']:cam.data.keyframe_insert(data_path=opt,frame=i+1)
    scr.frame_set(1)
    return cam,moving
def verify(starts=None):
    rows=[]
    for i in range(451):
        scr.frame_set(i+1)
        t=i/30.
        coords=manual(t)
        theta=travel(max(t-9,0))
        centers={}
        for ref in ('SHAFT','DRIVE','TUBE','CAP','INSERT1','INSERT2','LEAF'):
            o=next(o for o in scr.objects if o.get('ref')==ref and o.get('part')!='tape')
            M=matrix(byRef[ref]['cad']) if ref!='LEAF' else Matrix.Identity(4)
            expected=Matrix.Rotation(theta[o.get('motion')],4,'X') @ Matrix.Translation(mm(coords.get(ref,(0.,0.,0.)))) @ M
            err=max(abs(v)for row in (o.matrix_world-expected)for v in row)
            if err>1e-5:raise ValueError((ref,i,err))
            centers[ref]=mm3(o.matrix_world.translation)
        rows.append([t]+[a for key in centers for a in centers[key]])
    head=['time']+[key+'_'+d for key in centers for d in ['z','x','y']]
    with (engineering/'loader.csv').open('w',newline='')as f:
        c=csv.writer(f);c.writerow(head);c.writerows(rows)
    scr.frame_set(1)
    return len(rows)

