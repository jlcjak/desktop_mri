"""What can measurement and assignment do for the sample field?
The operator never sees the assembled field or the true strengths when
choosing the order. The same 80 simulated cubes face all recipes.
"""
from pathlib import Path
import sys,csv,json
import numpy as np
from scipy.spatial.transform import Rotation
from magnet import GAMMA,BR,probes,dipoles,cubes,geometry
from strays import stats
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'console'))
from sort_cubes import choose,locations
from six_faces import options,choose6,COLUMNS,FACES,C
from sort_cubes import influence
out=here/'results'

def study(n=120):
    rng=np.random.default_rng(5686)
    p,a,m=geometry()
    q,phi=locations()
    assert np.allclose(p,q)and np.allclose(phi,a)
    assert np.max(abs((C()-C().mean(0))[:,:,0]-influence()))<1e-10
    v=probes(8,8)
    base=cubes(v)-dipoles(p,m,v)
    R0=Rotation.from_euler('z',a[:,None])
    data=[]
    for seed in range(n):
        truth=Rotation.from_rotvec(rng.normal(0,np.pi/180,(80,3))).apply([1,0,0])*rng.normal(1.,.01,(80,1))
        real=BR*options(truth)
        read_error=rng.normal(size=truth.shape)
        choices={'first_64':(np.arange(64),np.zeros(64,dtype=int))}
        s=truth+read_error*.003
        choices['matched_64']=(np.argsort(abs(s[:,0]-np.median(s[:,0])))[:64],np.zeros(64,dtype=int))
        choices['two_faces_0.3pct']=(choose(s[:,0])[0],np.zeros(64,dtype=int))
        for noise in [0.,.003,.01,.025]:
            choices['vectors_'+str(noise)]=choose6(truth+read_error*noise)[:2]
        loc_rng=rng.normal(size=(64,3))
        offsets=rng.normal(size=4)
        turns=rng.normal(size=4)
        for loc,offset,turn in [(0.,0.,0.),(.05,.04,.05),(.15,.13,.15)]:
            Rp=Rotation.from_euler('z',np.repeat(turns*turn*np.pi/180.,16)[:,None])
            xyz=Rp.apply(p)+loc*loc_rng
            xyz[:,2]+=np.repeat(offset*offsets,16)
            for name,(order,roll) in choices.items():
                assert len(set(order))==64 and np.max(roll)<4
                field=base+dipoles(xyz,Rp.apply(R0.apply(real[order,roll])),v)
                span=np.ptp(np.linalg.norm(field,axis=1))*GAMMA
                data.append((seed,loc,name,span))
    with (out/'sorting.csv').open('w',newline='')as f:
        c=csv.writer(f)
        c.writerow(['virtual_box','position_sigma_mm','strategy','pp_Hz'])
        c.writerows(data)
    result={'runs':n,'rng_seed':5686,'samples':'Cylinder 16 mm diameter, 16 mm long',
        'model':'Finite ideal field plus dipolar tolerance changes. Unsorted, scalar and vector methods share each simulated box of 80.',
        'strength_sd':.01,'axis_sd_deg':1.,
        'location_cases':'0 ideal. 0.05 mm SD with 0.04 mm and 0.05 degree tray errors. 0.15 mm SD with 0.13 mm and 0.15 degree tray errors.',
        'meter':'Normally distributed independent error relative to primary face reading, applied after averaging opposite faces. Hypothetical.',
        'spreads_Hz':{}}
    for sigma in [0.,.05,.15]:
        d={}
        for name in choices:
            pp=np.array([v for _,sd,k,v in data if sd==sigma and k==name])
            d[name]=stats(pp)
        result['spreads_Hz'][str(sigma)]=d
        print(sigma,[(k,round(o['p50']))for k,o in d.items()],flush=True)
    (out/'sorting.json').write_text(json.dumps(result,indent=2)+'\n')

def probe():
    # Normal component for a probe offset sideways on the +Y face of a cube
    # magnetized along X, normalized to the reading at the +X face.
    from magpylib.func import cuboid_field
    q=[]
    for stand in [.5,1.,2.,4.,8.,12.]:
        c=stand+5
        delta=[0.,.025,.05,.1,.2,.4]
        pt=[[c,0.,0.]]+[[dx,c,0.]for dx in delta]
        B=cuboid_field('B',observers=np.array(pt),dimensions=(10,10,10),polarizations=(BR,0,0))
        q.append(dict(standoff_mm=stand,pole_mT=B[0,0]*1000,
                 **{str(dx):100*u/B[0,0] for dx,u in zip(delta,B[1:,1])}))
    print('Centred and off-centre sensitivity',[(x['standoff_mm'],round(x['0.1'],3))for x in q])
    (out/'probe-placement.json').write_text(json.dumps({'cross_error_pct_from_mm_offset':q},indent=2)+'\n')
def blank():
    template=here.parent/'console'/'cubes.csv'
    if template.exists():return
    with template.open('x',newline='')as f:
        c=csv.writer(f)
        c.writerow(COLUMNS)
        for i in range(80):c.writerow([f'Q{i+1:02d}']+['']*6)
if __name__=='__main__':
    probe();blank();study()

