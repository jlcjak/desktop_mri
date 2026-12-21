"""An independent check of left/right, up/down and motor/cap in the data.

Reads the plotted current paths and the two plate transforms. Follows the
physical current from each header, integrates its field numerically, uses
real 3-vectors for spin rotation in the laboratory, and produces ADC bytes
using the derivative of flux. The waveform generator never reads k-space,
the inverse coordinates, or the complex field model. No real data or USB.
RF rotations are ideal at pulse centres. The gradient areas are rectangular.
Main field is uniform +X. Assumes labelled straight cables and the measured
motor sign, no other sources of field. Position checks need a real phantom.
"""
import json,re,hashlib,io,zlib,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
from collections import defaultdict
from functools import lru_cache
import numpy as np
from scipy.spatial.transform import Rotation as R
from loopback import build,decode,leaf,Device,Shot,SYS_HZ,ADC_HZ
from verify_capture import check
from imaging import reconstruct
HERE=Path(__file__).parent.resolve()
ROOT=HERE.parents[1]
PLOT=ROOT/'mfg/gradient/gerbers'
gamma=42577478.
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def wire_graph():
    # Supported subset of the actual 4.6 mm plots. Apertures and solids are
    # audited independently by the CAM verifier. Use D01 path centre lines.
    G=defaultdict(list)
    pads={};links={}
    def add(a,b):
        G[a].append(b)
        G[b].append(a)
    for layer,z in [('F',1.6),('B',0.)]:
        file=PLOT/f'gradient-{layer}_Cu.gbr'
        data=file.read_text()
        assert '%FSLAX46Y46*%' in data and '%MOMM*%' in data
        pad=None;last=None;region=None
        for line in data.splitlines():
            if line.startswith('%TO.P,'):pad=tuple(line[6:-2].split(','))
            if line.startswith('%TO.C,'):part=line[6:-2]
            if line=='G36*':region=[]
            if line=='G37*':
                assert region[0]==region[-1] and part in ('L1','L2')
                links[part]=np.array(region)
                region=None
            hit=re.fullmatch(r'X(-?\d+)Y(-?\d+)D0([123])\*',line)
            if hit is None:continue
            x,y,mode=map(int,hit.groups())
            loc=x/1e6,y/1e6,z
            if region is not None:region.append(loc)
            elif mode==3:
                if pad and layer=='F':pads[pad]=loc
                pad=None
            elif mode==1:
                assert last is not None
                add(last,loc)
            last=loc
    for part,points in links.items():
        a,b=[pads[part,k]for k in ('1','2')]
        assert all((points.min(0)<=p).all() and (points.max(0)>=p).all() for p in (a,b))
        add(a,b)
    holes=re.findall(r'^X(-?[0-9.]+)Y(-?[0-9.]+)$',(PLOT/'gradient-PTH.drl').read_text(),flags=re.M)
    for a,b in holes:
        v=(float(a),float(b))
        if v+(0.,) in G:add(v+(1.6,),v+(0.,))
    def path(source,sink):
        p=[pads['J1',source]]
        while p[-1]!=pads['J1',sink]:
            possible=[v for v in G[p[-1]] if v not in p]
            assert len(possible)==1,(p[-1],possible,G[p[-1]])
            p+=possible
        return np.asarray(p)
    paths=[path('1','2'),path('3','4')]
    assert sum(len(w)-1 for w in paths)==sum(len(p) for p in G.values())//2
    return paths
def make_plates():
    source=json.loads((ROOT/'extra/design/placements.json').read_text())
    e=[np.array(next(p['scanner']for p in source if p['ref']==s)).reshape(3,4)for s in ('G1','G2')]
    # Read the physical on-board source and return from the connector nets.
    data=json.loads((HERE/'data/console-pads.json').read_text())
    assert data['board_sha256']==digest(ROOT/'boards/console/console.kicad_pcb')
    pins={(r[0],int(r[1])):r[2].lstrip('/')for r in data['pads'] if r[0] in ('J3','J4')}
    paths=wire_graph()
    pair=[]
    for j,key in enumerate(('T','A')):
        arm=[]
        for i,k in enumerate(('J3','J4')):
            frm,to=[pins[k,l]for l in (2*j+1,2*j+2)]
            nodes=[key+'_'+s for s in ['SRC','MID','RET']]
            sign=nodes.index(to)-nodes.index(frm)
            assert abs(sign)==1
            q=paths[j][::sign]
            v=q@e[i][:,:3].T+e[i][:,3]
            assert np.all(np.abs(v[:,0])>=19.19)
            arm.append(v)
        pair.append(arm)
    return pair
def induction(pair,xyz,count):
    # Gaussian quadrature, in mm. Field along B0 for 1 A.
    x,w=np.polynomial.legendre.leggauss(count)
    obs=np.asarray(xyz)[:,None,:]
    field=np.zeros(len(obs))
    for p in pair:
        dl=np.diff(p,axis=0)
        mid=(p[:-1]+p[1:])*.5
        for t,wt in zip(x,w):
            r=obs-(mid+dl*t*.5)
            val=(dl[:,1]*r[:,:,2]-dl[:,2]*r[:,:,1])/np.sum(r*r,axis=2)**1.5
            field+=.5*wt*1e-4*val.sum(1)
    return field
def calibration(arms,count):
    d=.02
    evals=np.vstack((np.zeros((1,3)),np.eye(3)*d,-np.eye(3)*d))
    v=np.stack([induction(p,evals,count)for p in arms])
    return np.column_stack((v[:,0],(v[:,1:4]-v[:,4:])/(2*d)))*1.e6

from loopback import Wire
class Probe(Wire):
    def __init__(self,lib,p,arms,sign):
        self.lib=lib;self.seq=0;self.armed=False;self.steps=0;self.usb=io.BytesIO()
        self.off_commands=0;self.max_move=0
        self.factors=[.6067782765,.6902845164]
        self.sign=sign
        self.p=p
        self.arms=arms
        self.points={}
        self.rng=np.random.default_rng(20261221)

    def shot(self,v):
        self.seq+=1
        first,n,centre,dds,err=decode(self.lib,v)
        hz=dds*(SYS_HZ/2**32)
        s=Shot(*v)
        if self.steps not in self.points:
            angle=self.sign*2*np.pi*self.steps/4075.77
            xyz=R.from_rotvec([0.,0.,angle]).apply(self.p)
            bx=[current*induction(arm,[xyz],48)[0]for current,arm in zip(self.factors,self.arms)]
            self.points[self.steps]=bx
        # A carrier locked to +X induces a transverse field. Solve both
        # fast pulse rotations and the free laboratory precession. Before
        # and after lobes always have the same physical current direction.
        def around(dt):return R.from_rotvec([-2*np.pi*dt,0.,0.])
        def flip(t,phase,size):return R.from_rotvec(around(hz*t*1e-6+phase*.25).apply([0.,0.,-size]))
        pre=post=0.
        for b,t in zip(self.points[self.steps],(s.t,s.a)):
            if t<0:pre+=gamma*b*(-t)*1.e-6
            else:post+=gamma*b*t*1.e-6
        m=flip(256,s.phase,np.pi/2).apply([1.,0.,0.])
        m=around(hz*s.tau*1e-6+pre).apply(m)
        m=flip(256+s.tau,1,np.pi).apply(m)
        m=around(post).apply(m)
        # When dM/dt = gamma M x B and Bx > 0, the voltage -dMz/dt
        # at the Z coil is proportional to My. A constant RX phase is harmless.
        t=(first+np.arange(n)-2.5)/22.+.0015
        a=-2*np.pi*hz*(t-256-s.tau)*1e-6+.429
        my=m[1]*np.cos(a)-m[2]*np.sin(a)
        y=124+10*my+self.rng.normal(0,1.45,len(t))
        raw=np.rint(y).astype('u1').tobytes()
        return f'DATA {self.seq} {n} {first} {centre} {dds} 1500 {zlib.crc32(raw):08x}\n'.encode()+raw+b'\n'

def replay(lib,tmp,arms,p,sign):
    tmp.mkdir()
    link=Probe(lib,p,arms,sign)
    a=leaf.parse(['scan','--preset','volume','--pairs','1','--takeup','0','--direction',str(sign),'--window','.35','--out',str(tmp)])
    stamp='Simulated physical voltage. Cartesian spin rotations.'
    save=np.savez_compressed
    def mark(path,**kw):
        kw['origin']=stamp
        save(path,**kw)
    with Device('EMULATED',covered=True,link=link)as device:
        (tmp/'run.json').write_text(json.dumps({'instrument':stamp,'args':vars(a),'origin':stamp},default=str))
        capture=leaf.Capture(a,device)
        try:
            with patch('leaf.time.sleep'),patch('numpy.savez_compressed',mark),patch('leaf.save_view'),redirect_stdout(io.StringIO()):
                leaf.measure(a,device,capture)
        finally:capture.close()
    r=check(tmp)
    assert r['source']==stamp and r['max_clipped']==0.
    g=leaf.get_grid(a)
    def peak(v):
        xyz=np.array(np.unravel_index(np.argmax(v.real),v.shape))[::-1]
        return (xyz-3)*24./7.
    with np.load(tmp/'reconstruction.npz')as data:
        est=peak(data['volume'])
        old=peak(reconstruct(data['k'].conjugate(),g,a.tau,window=a.window))
    print(sign,np.round(p,2),np.round(est,2),np.round(old,2),link.seq,flush=True)
    assert np.allclose(p,est)
    assert not np.allclose(p,old)
    return dict(direction=sign,point_xyz_mm=p.tolist(),peak_xyz_mm=est.tolist(),
                deliberately_unconverted_peak_xyz_mm=old.tolist(),frames=link.seq)
def run():
    arms=make_plates()
    cal=calibration(arms,48)
    delta=float(np.max(abs(cal-calibration(arms,64))))
    print('microtesla/A, mT/m/A xyz',cal,delta,flush=True)
    assert delta<1e-6 and cal[0,2]<-10 and cal[1,3]>11
    lst=[]
    with tempfile.TemporaryDirectory()as d:
        path=Path(d)
        lib=build(path)
        for sign in (1,-1):
            for point in [(1,-1,1),(-1,1,-1),(0,1,-1),(1,0,0)]:
                p=np.array(point)*24./7.
                lst.append(replay(lib,path/str(len(lst)),arms,p,sign))
    files=[*sorted(PLOT.glob('gradient-?_Cu.gbr')),PLOT/'gradient-PTH.drl',ROOT/'extra/design/placements.json',
           ROOT/'extra/console/leaf.py',ROOT/'extra/console/instrument.py',ROOT/'extra/console/imaging.py',
           ROOT/'extra/firmware/sequence.c',HERE/'data/console-pads.json',Path(__file__).resolve()]
    result={'method':__doc__,'input_sha256':{str(k.relative_to(ROOT)):digest(k) for k in files},
        'T_A_offsets_uT_per_A_and_slopes_xyz_mTm_per_A':cal.tolist(),
        'quadrature_delta':delta,'tests':lst,'frames':sum(x['frames']for x in lst)}
    (HERE/'results/axis-check.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':run()
