"""Screen the two-layer receiver layout for unintended capacitive feedback.

Quasistatic, SI in the field solve, millimetres in the geometry. The top
copper surfaces are held at prescribed potentials, unknown gaps have zero
free charge. Air above a continuous resist film, uniform FR4 over ideal
infinite back ground. Harmonic extension into the two half spaces uses a
periodic finite-difference lattice in x and y and exact propagation in z.
Solve the air gap surface potential with conjugate gradients. Sum signed
electrode charges at unit voltage for each column of the Maxwell matrix.
The remaining copper is grounded. No package, connector, hole barrel,
coil, wiring, inductive, shared return, radiated or switched load model.
This calculation cannot certify stability, sensitivity or EMC compliance.

With no flags use CPU. --gpu 1 uses the second GPU through optional CuPy.
"""
from pathlib import Path
import numpy as np
from return_paths import traces,data,via_rows,copper,F
from shapely import contains_xy,union_all,prepare,box,Point
from collections import defaultdict
import hashlib,sys,math,json,time,argparse
HERE=Path(__file__).parent
OUTPUT=HERE/'results'/'electric.json'
EPS=8.8541878128e-12
receiver='TANK /SEND /LIM CLIP /IN1 /FB1 OUT1 /IN2 /FB2 OUT2 /IN3 /FB3 OUT3 /VIN BIAS'.split()
extra='/CSEL0 /CSEL1 /CSEL2 /CSEL3 /CSEL4 /CSEL5 ADC_CLK CLK_SRC'.split()
ports=receiver+extra
def geometry():
    p=json.loads((HERE/'data'/'console-pads.json').read_text())
    digest=hashlib.sha256((HERE.parents[1]/data['provenance']['board']).read_bytes()).hexdigest()
    assert p['board_sha256']==data['provenance']['board_sha256']==digest
    shapes=defaultdict(list)
    for k,s in traces(data)[1][F].items():shapes[k].append(s)
    for k,q,w,d in via_rows():shapes[k].append(q.buffer(w/2))
    for ref,number,k,x,y,w,h,ang,l,shape in p['pads']:
        if not number or l not in ('F.Cu','*.Cu'):continue
        if ang%180:w,h=h,w
        assert ang%90==0
        # Round rectangles approximated with 20% radius, true aspect ratio.
        x-=75;y-=55
        r=min(w,h)*({'oval':.5,'roundrect':.2,'circle':.5}.get(shape,0))
        if abs(w-h)<1e-8 and r==w*.5:z=Point(x,y).buffer(r)
        elif r:
            r*=.99999;z=box(x-.5*w+r,y-.5*h+r,x+.5*w-r,y+.5*h-r).buffer(r)
        else:z=box(x-.5*w,y-.5*h,x+.5*w,y+.5*h)
        shapes[k].append(z)
    # Pad-only features such as ground test points are absent from the CPL.
    for ref in ('TP1','TP2','TP3','TP4','TP5'):
        for num,k,x,y,w,h in data['pads'][ref]:
            shapes[k].append(Point(x-75,y-55).buffer(w*.5))
    geom={n:union_all(t) for n,t in shapes.items()}
    for k in ports:assert k in geom and geom[k].area>0
    return geom,copper()[0]
def grid(geom,plane,pitch=.08,period=(192,120),fill=True,shift=0):
    dimensions=[round(t/pitch) for t in period]
    x,y=[(np.arange(n)-n*.5+shift)*pitch+c for n,c in zip(dimensions,(75,45))]
    assert min(x)<-1 and max(x)>151 and min(y)<-1 and max(y)>91
    # Zero for an insulating surface, one for reference copper, positive
    # electrode indices from two onwards. All cells lie on the same lattice.
    label=np.zeros((len(y),len(x)),np.uint8)
    def mark(a,i):
        xmin,ymin,xmax,ymax=a.bounds
        ix=slice(*x.searchsorted([xmin-pitch,xmax+pitch]));iy=slice(*y.searchsorted([ymin-pitch,ymax+pitch]))
        prepare(a)
        region=label[iy,ix]
        for j in range(0,len(region),192):
            sub=region[j:j+192]
            mask=contains_xy(a,x[ix][None,:],y[iy][j:j+192,None])
            if i>=2:assert not sub[mask].any(),(ports[i-2],np.sum(sub[mask]!=0))
            sub[mask]=i
    if fill:mark(plane,1)
    for k,g in geom.items():
        if k not in ports:mark(g,1)
    for j,k in enumerate(ports):mark(geom[k],j+2)
    area=np.bincount(label.ravel())*pitch*pitch
    rel=np.array([area[i+2]/geom[k].area for i,k in enumerate(ports)])
    assert abs(rel-1).max()<.30
    return label,float(abs(rel-1).max())
def response(xp,shape,pitch,h=1.51,er=4.4,mask=.015,erm=3.35):
    # Discrete symbol of the horizontal Laplacian. Arbitrary constants
    # are referenced to the ground plane, DC admittance is er/h.
    ny,nx=shape
    ky=2*np.sin(np.pi*np.fft.fftfreq(ny))[:,None]/pitch
    kx=2*np.sin(np.pi*np.fft.rfftfreq(nx))[None,:]/pitch
    k=xp.sqrt(xp.asarray(ky**2)+xp.asarray(kx**2));k[0,0]=1.
    films=xp.tanh(k*mask)
    yt=erm*(1.+erm*films)/(erm+films)
    y=k*(yt+er/xp.tanh(k*h))
    y[0,0]=er/h
    # k per mm, pitch in mm. Output in fF per lattice point at one volt.
    return y*(EPS*pitch**2*1.e12)
def solver(xp,label,pitch,model):
    shape=label.shape
    adm=response(xp,shape,pitch,**model)
    grid=xp.asarray(label)
    free=grid==0
    ix=[xp.flatnonzero(grid==2+k) for k in range(len(ports))]
    def apply(m):return xp.fft.irfft2(adm*xp.fft.rfft2(m),s=shape)
    def dot(u,v):return xp.sum(u*v)
    def measure(net):
        j=ports.index(net)
        drive=(grid==j+2).astype(xp.float64)
        potential=drive.copy()
        q=apply(potential)
        r=-q*free
        d=r.copy()
        rs=dot(r,r);rr=float(rs)
        assert rr>0.
        for n in range(330):
            w=apply(d)*free
            a=rs/dot(d,w)
            potential+=a*d
            r-=a*w
            ns=dot(r,r)
            if n%6==5 and float(ns)<rr*1.e-23:break
            d=r+(ns/rs)*d
            rs=ns
        rel=math.sqrt(float(ns)/rr)
        assert rel<1.e-10 and float(potential.min())>-1.e-8 and float(potential.max())<=1.00001
        q=apply(potential).ravel()
        values=[float(q[z].sum()) for z in ix]
        assert values[j]>1
        assert max(v for i,v in enumerate(values) if i!=j)<1.e-6
        return dict(n=n+1,residual=rel,fF=dict(zip(ports,values)))
    return measure
def run(xp,nets,coarse,plane,**cfg):
    pitch=cfg.pop('pitch')
    model=cfg.pop('model',{})
    start=time.monotonic()
    label,area=grid(coarse,plane,pitch,**cfg)
    print(label.shape, 'cell mm',pitch, 'area error',round(area,5),flush=True)
    solve=solver(xp,label,pitch,model)
    cols={}
    for k in nets:
        c=solve(k);cols[k]=c
        print(k,c['n'],'C',round(c['fF'][k],4),'IN1',round(c['fF']['/IN1'],6),'TANK',round(c['fF']['TANK'],6),round(time.monotonic()-start,1),flush=True)
    matrix=np.array([[cols[k]['fF'][j]for k in nets]for j in nets])
    skew=float(abs(matrix-matrix.T).max())
    assert skew<1.e-5 and (np.linalg.eigvalsh(matrix)>0).all() and (matrix.sum(0)>0).all()
    return dict(pitch_mm=pitch,shape=label.shape,max_area_relative_error=area,cell=cfg,model=model,
        reciprocity_max_abs_fF=skew,columns=cols)
def validation(xp):
    # Independent reference, a 1 mm long strip above the plane with guard
    # copper on both sides. All-electrodes-high checks the exact DC solution.
    from coupled import matrices
    h=1.51
    plate=float(response(xp,(256,256),.05)[0,0])/.05**2
    exact=EPS*4.4/h*1.e12
    assert abs(exact/plate-1)<1.e-12
    a,b=matrices([('drive',-.50,.50)],(-.75,.75),step=.018,copper=.001)
    reference=float(b[0,0]*1.e12) # F/m to fF/mm
    tests=[]
    for dx in (.05,.025,.0125,.00625):
        x=(np.arange(round(24/dx))+.5)*dx-12
        z=np.zeros((8,len(x)),np.uint8)
        z[:,abs(x)>.75]=1
        z[:,abs(x)<.5]=2
        k=solver(xp,z,dx,{})('TANK')
        C=k['fF']['TANK']/(8*dx)
        tests.append(dict(dx=dx,fF_mm=C,error=(C-reference)/reference))
    assert abs(tests[-1]['error'])<.05
    return dict(plate_fF_mm2=plate,reference_fF_mm=reference,reference='Independent 2D finite-volume solution from coupled.py, 1 um copper, 1 mm strip with 0.25 mm coplanar edge gaps',test=tests)
def sensitivity(result):
    k=result['columns']
    return {v:{n:-sum(k[x]['fF'][n]for x in outputs)for n in ['TANK','CLIP','/IN1','/FB1']} for v,outputs in
            [('output',['OUT3','/VIN']),('clock',['ADC_CLK','CLK_SRC'])]if all(x in k for x in outputs)}
if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__)
    app.add_argument('--gpu',type=int)
    args=app.parse_args()
    xp=np
    if args.gpu is not None:
        import cupy as xp
        xp.cuda.Device(args.gpu).use()
    results={'scope':__doc__,'input_sha':data['provenance']['board_sha256'],'nets':ports,
             'assumptions':{'FR4_er':4.4,'insulation_mm':1.51,'mask_er':3.35,'mask_mm':.015,
             'foil':'zero thickness, ideal equipotential conductors','unselected_nets':'AC grounded',
             'cell_mm':[192,120]},'validation':validation(xp),'cases':{}}
    print(results['validation'],flush=True)
    geom,front=geometry()
    core=['/VIN','OUT3','/IN1','TANK','ADC_CLK','CLK_SRC']
    for name,electrodes,kwargs in [
      ('coarse',ports,dict(pitch=.1,shift=.37)),
      ('layout',ports,dict(pitch=.05,shift=.12)),
      ('fine',core,dict(pitch=.025,shift=.63)),
      ('period',core,dict(pitch=.05,shift=.12,period=(256,160))),
      ('no_front_ground_pour',core,dict(pitch=.05,shift=.12,fill=False)),
      ('stack_low',core,dict(pitch=.05,shift=.12,model=dict(h=1.36,er=4,mask=.01))),
      ('stack_high',core,dict(pitch=.05,shift=.12,model=dict(h=1.66,er=4.8,mask=.024)))]:
        item=run(xp,electrodes,geom,front,**kwargs)
        item['mutual_fF']=sensitivity(item)
        results['cases'][name]=item
        print(name,item['mutual_fF'],flush=True)
        if args.gpu is not None:
            xp.fft.config.get_plan_cache().clear()
            xp.get_default_memory_pool().free_all_blocks()
    results['hashes']={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()for p in
           (HERE/'electric.py',HERE/'data'/'copper.json.gz',HERE/'data'/'console-pads.json',HERE/'return_paths.py',HERE/'coupled.py')}
    OUTPUT.write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
