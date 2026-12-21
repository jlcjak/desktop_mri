"""Fixed-camera showcase rig, in millimetres. Disc and motor axis are horizontal.
The visible leads follow the measured path model. Tape stripes and cable sleeves
are surface and harness illustrations, not extra manufactured solids.
"""
exec(compile(open(view+'style.py').read(),'style.py','exec'))
import numpy as np
from bisect import bisect
movement=np.load(engineering/'movement.npz')
def travel(t):
    m0=movement['barrel'][0]
    return {k:float(np.interp(t,movement['time'],movement[k])-m0) for k in ('shaft','drive','barrel')}

def polyline(name,pts,diameter,mat,group,ref="loom",motion="fixed",resolution=3):
    curve=bpy.data.curves.new(name,"CURVE")
    curve.resolution_u=1;curve.dimensions='3D'
    curve.bevel_depth=diameter*.0005;curve.bevel_resolution=resolution;curve.use_fill_caps=True
    line=curve.splines.new('POLY')
    line.points.add(len(pts)-1)
    line.points.foreach_set('co',[k for p in pts for k in (*xyz(p),1.)])
    curve.materials.append(mat)
    o=bpy.data.objects.new(name,curve);group.objects.link(o)
    o["assembly"]="harness";o['motion']=motion;o['ref']=ref;o["part"]="dressing"
    return o

def tube_group(c,mat,materials,sleeve=None):
    v=np.array(c['path'])
    # Minimal twist frame. Round bundles retain their stated cross section.
    path=np.r_[0,np.cumsum(np.linalg.norm(np.diff(v,axis=0),axis=1))]
    total=path[-1]
    scale=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-10)
    tangent=scale(np.gradient(v,axis=0))
    u=np.array([0.,0.,1.]);U=[];V=[]
    for t in tangent:
        u=scale(u-t*(u@t))
        U.append(u);V.append(np.cross(t,u))
    U=np.array(U);V=np.array(V)
    def sub(v,a,b):
        x=np.r_[a,path[(path>a)&(path<b)],b]
        return np.stack([np.interp(x,path,c) for c in v.T],axis=1)
    def leadgroup(layer):
        cable=c['key'];pitch=.77
        colors=materials if cable!='motor' else [materials[i] for i in [3,0,1,2,4]]
        k=len(colors)-(1 if cable!='motor' else 0)
        ring=1.30 if k==5 else 1.08
        # A quarter twist over the long body, and a short fan to the connector.
        for j,color in enumerate(colors[:k]):
            phi=2*pi*j/k+.35+np.sin(path*.047)*.22
            offset=ring*(U*np.cos(phi)[:,None]+V*np.sin(phi)[:,None])
            start=2.4 if k==4 else 0.
            cord=polyline(cable+' / '+str(j+1),sub(v+offset,start,total-2.45),1.46,
                    color,layer,cable+' lead',resolution=2)
        # White moulded strain relief at the wire exit, the PCB connector is the KiCad body.
        a=1 if cable=='motor' else 0
        if not a:
            polyline(cable+' plug',sub(v,0,3.8),4.3,mat['socket'],layer,cable+' lead')
        polyline(cable+' return',sub(v,total-4.1,total),4.5,mat['socket'],layer,cable+' lead')
        if sleeve is not None:
            start,end=(12.,total-13.) if k==4 else (5.,total-15.)
            polyline(cable+' bundle',sub(v,start,end),c['od'],sleeve,layer,cable+' lead')
            for i in [start,end-3.5]:
                polyline(cable+' band',sub(v,i,i+3.5),c['od']+.09,mat['charcoal'],layer,cable+' lead')
        if cable=='motor':
            for j in [223,373]:
                polyline(cable+' extension',sub(v,j-6,j+5),6.4,mat['socket'],layer,'motor lead')
                polyline(cable+' joint',sub(v,j-4,j-2),6.6,mat['nylon'],layer,'motor lead')
    return leadgroup

def dress(M,external=True,loom=True):
    cc=bpy.data.collections.new("Wire paths");scr.collection.children.link(cc)
    wire=[mkmat("Wire "+str(i),v,.57) for i,v in enumerate(['355784','A04F4F','D3AC54','2B3237','C57536'])]
    for c in cables:
        if c['key'] in ('SEND','TANK'):
            polyline(c['key'],c['path'],c['od'],M[c['color']],cc,c['key'])
        else:tube_group(c,M,wire,M[c['color']] if loom else None)(cc)
    if external:
        for name,points,r,coat in [
            ('Low voltage supply',[[-56.55,-80.7,136],[-81,-80.7,136]],9.4,'charcoal'),
            ('DC strain relief',[[-79,-80.7,136],[-92,-80.7,136]],5.8,'charcoal'),
            ('USB plug',[[93.5,-84.7,90.5],[112,-84.7,90.5]],6.3,'charcoal'),
            ('USB jacket',[[111,-84.7,90.5],[121,-84.7,90.5]],4.8,'charcoal')]:
            polyline(name,points,r,M[coat],cc,name)
        def bezier(pts):
            q=np.linspace(0,1,80)[:,None];p=1-q
            return p**3*pts[0]+3*p*p*q*pts[1]+3*p*q*q*pts[2]+q**3*pts[3]
        points=[[-90,-80.7,136],[-153,-80.7,136],[-125,-106,215],[-176,-106,302]]
        polyline("Supply cord",bezier(points),3.7,M['charcoal'],cc,'5V')
        usb_points=bezier([[120,-84.7,90.5],[172,-84.7,90.5],[200,-106,155],[389,-106,168]])
        # Continue across the studio floor until the cable exits the frame.
        polyline("USB cord",np.vstack([usb_points,bezier([[389,-106,168],[575,-106,181],
                  [765,-106,270],[1060,-106,490]])[1:]]),4.,M['charcoal'],cc,'USB')
    # One long and two shorter narrow tape witness marks on the driver.
    # Place outside the plate and away from the contact surfaces.
    for j,(a,b,phi,w) in enumerate([(-120,-76,1.8,2.85),(-111,-90,4.0,2.85),(-111,-97,5.75,2.85)]):
        p=np.linspace(-w/14,w/14,17)
        p0=phi+p
        slots=[]
        curve=bpy.data.curves.new("Tape",type="CURVE")
        curve.dimensions='3D';curve.resolution_u=1
        # A flat cylindrical patch traced over the actual outside of the driver.
        # The 0.045 mm radial offset denotes adhesive film.
        points=[xyz((7.045*cos(q),7.045*sin(q),z)) for q in p0 for z in [a,b]]
        faces=[(i,i+1,i+3,i+2)for i in range(0,len(points)-2,2)]
        geom=bpy.data.meshes.new("Witness patch");geom.from_pydata(points,[],faces);geom.update()
        geom.materials.append(M['signal' if j==0 else 'foam'])
        ob=bpy.data.objects.new('Mark '+str(j+1),geom)
        cc.objects.link(ob);ob['ref']='DRIVE';ob['motion']='drive';ob['part']='tape';ob['assembly']='rotating'
        bpy.data.curves.remove(curve)
    return cc
def capture():
    return {o.name:o.matrix_world.copy() for o in scr.objects if o.get('motion')}
def pose(loc,t):
    theta=travel(t)
    for name,m in loc.items():
        o=bpy.data.objects[name]
        k=o.get('motion')
        o.matrix_world=(Matrix.Rotation(theta[k],4,'X')@m if k in theta else m)
def make_rig(external=True,loom=True,table=-108.02):
    reset()
    M=palette()
    rig=create_assets(placements,M)
    dress(M,external,loom)
    light_setup(M,table)
    bpy.context.view_layer.update()
    loc=capture()
    return M,rig,loc
def operator(external=False,loom=True):
    M,r,starts=make_rig(external,loom)
    camera=view_from((-151,-1040,324),(0.,0.,-29.),434)
    pose(starts,0.)
    return M,r,starts,camera


