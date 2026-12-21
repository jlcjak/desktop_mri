"""Synthetic consistency test, no meter or machine. These trials do not certify
the assembly or model the environment, laboratory accuracy or a safe threshold.
All individual poles must be inspected. Only whole-tray reversals are targeted.
"""
from pathlib import Path
import numpy as np
import sys,json,hashlib
from magnet import perturbations,geometry,dipoles
from polarity import rings,roll,items,B
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'console'))
from check_field import compare
res=here/'results'
def solve(n=1200):
    seed=385508
    rng=np.random.default_rng(seed)
    p,a,m=geometry()
    q=rings()
    z0=np.zeros((1,3))
    sign=np.diag([-1.,1.,-1.])
    models=[]
    for j in range(4):
        ids=slice(j*16,(j+1)*16)
        mplane=p[16*j,2]
        centre=items[f'PAN{j+1}'][2,3]+7.3
        v=np.array([[0,0,mplane]])
        shift=np.array([0,0,2*centre])
        def bias(S,y):
            return B(S,y).sum(0)[0,0]-1000*dipoles(S[:,:,3],S[:,:,:3][:,:,0]*1.24,y)[0,0]
        models.append((ids,v,shift,bias(q[ids],v),bias(q[ids],z0),bias(roll(q[ids],centre),z0)))
    trials=np.array([[bool(k>>j&1)for j in range(4)]for k in range(16)])
    flagged=np.zeros(len(trials),int);delta=[]
    for pp,mm in perturbations(n,seed+1):
        unit=rng.uniform(.93,1.10)
        gain=rng.uniform(.98,1.02)
        offset=rng.uniform(-.08,.08)
        meter=lambda s:np.round(unit*gain*s+offset+rng.normal(0,.05,np.shape(s)),2)
        finalpos=rng.uniform(-1,1,(1,3))
        measured=[];normal=[];inverted=[]
        for ids,v,shift,h,a,b in models:
            x,y=pp[ids],mm[ids]
            measured.append(meter(1000*dipoles(x,y,v+rng.uniform(-1,1,(1,3)))[0,0]+h))
            normal.append(1000*dipoles(x,y,finalpos)[0,0]+a)
            inverted.append(1000*dipoles(x@sign+shift,y@sign,finalpos)[0,0]+b)
        obs=meter(np.where(trials,inverted,normal).sum(1))
        for index,val in enumerate(obs):
            try:
                result=compare(measured,val)
                flagged[index]+=bool(result['flags'])
                if index==0:delta.append(result['residual_pct'])
            except ValueError:flagged[index]+=1
    print('Correct assemblies flagged',flagged[0],n,'reversed flagged',sum(flagged[1:]),n*15)
    print('p01, median and p99 deviation',np.percentile(delta,[1,50,99]))
    assert np.all(flagged[1:]==n)
    doc=dict(scope=__doc__,conditions='Exact finite cuboid nominal with dipole perturbations. Within-set SD 1% in strength, 1 degree axis per component, 0.15 mm position, 0.13 mm axial tray offset and 0.15 degree roll. Plus/minus 1 mm probe per coordinate, gain 0.98 to 1.02, offset ±0.08 mT, 0.05 mT independent SD, 0.01 mT rounding, common lot scaling 0.93 to 1.10. Isolated trays read correctly, then 16 assembly orientations. Assumptions only.',
             seed=seed,packs=n,correct_residual_p01_p50_p99_pct=np.percentile(delta,[1,50,99]).tolist(),
             assemblies=[dict(reversed=[1+j for j,r in enumerate(t)if r],holds=int(h))for t,h in zip(trials,flagged)],
             sha256={str(k.relative_to(here.parents[1])):hashlib.sha256(k.read_bytes()).hexdigest()for k in [Path(__file__).resolve(),here/'polarity.py',here/'magnet.py',here.parent/'design'/'placements.json',here.parent/'console'/'check_field.py']})
    (res/'field-trials.json').write_text(json.dumps(doc,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':solve()
