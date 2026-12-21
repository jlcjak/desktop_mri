"""Run with the Blender integration in an empty analysis scene.
Set project to the root folder. This reads the three archived animations,
evaluates every frame in its own dependency graph and checks object transforms.
Never overwrites an input scene. No rendering, no CAD edits.
"""
from pathlib import Path
import bpy,math,json,hashlib
import numpy as np
from mathutils import Matrix,Vector

base=Path(project)
st=base/'extra/studio'
data=base/'extra/engineering/results'
ref={p['ref']:p for p in json.loads((base/'extra/design/placements.json').read_text())}
movement=np.load(data/'movement.npz')
def unwind(t):
    return {k:float(np.interp(t,movement['time'],movement[k])-movement['barrel'][0])for k in ('shaft','drive','barrel')}
def transition(t,a,b):
    f=np.clip((t-a)/(b-a),0.,1.)
    return 1-f**3*(10+f*(-15+6*f))
def displacements(t):
    x=136*transition(t,3.8,7.36)
    return {'INSERT1':(x,17*transition(t,1.58,2.96),31*transition(t,2.14,3.70)),
            'INSERT2':(x,0,0),'CAP':(x+23*transition(t,7.48,8.80),0,0),
            'LEAF':(x,0,12*transition(t,.54,1.95))}
def transform(o):
    r=o.get('ref')
    if r=='Specimen':return Matrix.Rotation(-1.5,4,'X')
    if o.get('part')=='tape' or r not in ref:return Matrix.Identity(4)
    m=ref[r]['cad']
    return Matrix([m[i:i+3]+[m[i+3]*.001]for i in [0,4,8]]+[[0,0,0,1]])
def err(m):
    return max(abs(v)for row in m for v in row)
def inspect(sc,case):
    assert [sc.frame_start,sc.frame_end,sc.render.fps]==[1,450,30]
    assert sc.render.fps_base==1.
    seen={o.get('ref')for o in sc.objects}
    assert set(ref)<=seen,(case,sorted(set(ref)-seen))
    items=[(o,o.get('motion'),o.get('ref'),transform(o))for o in sc.objects if o.get('motion')]
    assert all(o[1] in ('shaft','drive','barrel','fixed')for o in items)
    movers=[x for x in items if x[1]!='fixed']
    fixed=[x for x in items if x[1]=='fixed']
    errors={};max_static=0.;peak_translation_mm=0.;camera_delta=0.
    with bpy.context.temp_override(scene=sc,view_layer=sc.view_layers[0]):
        sc.frame_set(1)
        g=bpy.context.evaluated_depsgraph_get()
        g.update()
        cam1=sc.camera.evaluated_get(g).matrix_world.copy()
        for i in range(450):
            t=i/30.
            sc.frame_set(i+1)
            theta=unwind(max(0,t-9)if case=='loading'else t)
            offs=displacements(t)if case=='loading'else {}
            g=bpy.context.evaluated_depsgraph_get()
            cam=sc.camera.evaluated_get(g)
            camera_delta=max(camera_delta,err(cam.matrix_world-cam1))
            for o,k,key,m in movers:
                expect=Matrix.Rotation(theta[k],4,'X') @ Matrix.Translation(Vector(offs.get(key,(0,0,0)))*.001) @ m
                ob=o.evaluated_get(g)
                dif=err(ob.matrix_world-expect)
                if dif>1.e-5:raise ValueError((case,i+1,o.name,key,dif))
                peak_translation_mm=max(peak_translation_mm,1000*(ob.matrix_world.translation-expect.translation).length)
                errors[key]=max(errors.get(key,0.),dif)
            for o,k,key,m in fixed:
                dif=err(o.evaluated_get(g).matrix_world-m)
                if dif>1.e-5:raise ValueError((case,i+1,o.name,key,dif))
                max_static=max(max_static,dif)
    assert (camera_delta<1.e-6)==(case=='indexer')
    return dict(checked_frames=450,placements=len(ref),fixed_meshes_and_leads=len(fixed),moving_meshes=len(movers),
        object_checks=450*len(items),max_fixed_error=max_static,max_moving_error=errors,
        max_moving_translation_error_mm=peak_translation_mm,camera_static=camera_delta<1.e-6)
def audit():
    report={}
    for case in ('indexer','cutaway','loading'):
        with bpy.data.libraries.load(str(st/(case+'.blend')),link=False)as (src,out):out.scenes=src.scenes
        sc=out.scenes[0]
        try:report[case]=inspect(sc,case)
        finally:bpy.data.scenes.remove(sc)
    paths=[base/'extra/design/placements.json',data/'movement.npz',st/'motion_audit.py']
    paths+=[st/(k+'.blend') for k in report]
    paths+=[base/'extra/media'/(k+'.mp4') for k in ['desktop-mri','inside','loading']]
    d=dict(method='Evaluated stored Blender animation for all 450 video frame times in three scenes. Machine coordinates compared to design and dynamics. Loading trajectory is scripted. Matrices mix rotation coefficients and position in metres. Compositing, sensors, magnet handling, elastic deformation and the post-print pin are outside this comparison.',tool=bpy.app.version_string,
        hashes={str(p.relative_to(base)):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},cases=report)
    (data/'frame-audit.json').write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
    return report
result=audit()
