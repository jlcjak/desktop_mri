"""Fixture dry-fit stress scenarios. Inputs are illustrative, not supplier specs.
The measured stack can be tested independently with extra/console/check_ties.py.
"""
from pathlib import Path
import numpy as np
import csv,sys,json
D=Path(__file__).parent
sys.path.insert(0,str(D.parent/'console'))
from check_ties import FIELDS,margin
cfg=json.loads((D.parent/'design'/'dimensions.json').read_text())
items={row['ref']:row for row in json.loads((D.parent/'design'/'placements.json').read_text())}
def sections():
    r=cfg['rings']
    rods=cfg['rods']
    out=[('BRIDGE',8),('SLEEVE1',rods['bridge_length']),('REAR',8)]
    for i in range(1,5):
        out.extend([('PAN'+str(i),r['tray']),('LID'+str(i),r['lid'])])
        if i<4:out.append(('SP'+str(i)+'-1',r['spacers'][i-1]))
    out.append(('FRONT',8))
    # Do these lengths actually follow the positions used in the assembly?
    end=cfg['motor']['front_z']
    for k,L in out:
        transform=items[k]['scanner']
        ref=transform[-1] if transform[-2]>0 else transform[-1]-L
        assert np.isclose(ref,end), (k,ref,end)
        end+=L
    assert np.isclose(end,cfg['frame']['front_z0'])
    assert len(out)==15 and np.isclose(sum(q for _,q in out),191)
    return out
def bounds(q):return [round(float(x),4)for x in np.percentile(q,[.1,1,50,99,99.9])]
def trial(N=50000,seed=5,fitted=True,stock=200,washer_mm=.5):
    rng=np.random.default_rng(seed)
    # Shared vertical scale, individual errors and variation across the four
    # bearing faces. Three discontinuous spacers and four sleeves at each corner.
    # Shared plates have a common offset plus a smaller residual for flatness.
    scale=rng.normal(1,.00065 if fitted else .0012,(N,1))
    part=.027 if fitted else .058
    face=.012 if fitted else .030
    spans=[]
    for k,L in sections():
        separate=k.startswith('SLEEVE') or k.startswith('SP')
        h=L*scale+rng.normal(0,part,(N,4 if separate else 1))
        spans.append(h+rng.normal(0,face,(N,4)))
    height=sum(spans)
    # Illustrative deviations only. A 200 mm listing is not a measured length.
    offset=rng.uniform(-.35,.35,(N,1))
    rods=stock+offset+rng.uniform(-.15,.15,(N,4))
    washes=rng.uniform(washer_mm-.05,washer_mm+.05,(2,N,4));nuts=rng.uniform(3.05,3.30,(2,N,4))
    ex=margin(rods,height,*washes,*nuts)
    # Conservative: each longitudinal line is independent. A rigid bridge
    # shares the load across the corners and needs its own squareness check.
    tip=ex.min(axis=1)/2.
    sd=np.ptp(height,axis=1)
    return dict(trials=N,stock_mm=stock,scale_sigma=.00065 if fitted else .0012,print_sigma_mm=part,
                flat_sigma_mm=face,stack_p= bounds(height),corner_range_p=bounds(sd),worst_balanced_tip_p=bounds(tip),
                insufficient_full_nut_height=int(np.sum(tip<0)),under_one_full_pitch=int(np.sum(tip<.70)),
                under_pitch_with_measurement_guard=int(np.sum(tip<.8)))
def lead_clearance(length,route='paths-short'):
    # Include the observed sampling interval of each cable, the full
    # conductor bundle diameter and the nominal outer radius of the rod.
    paths=json.loads((D/'results'/(route+'.json')).read_text())
    best=np.inf
    extra=.5*(length-200.)
    for rod in range(1,5):
        x,y,z=items['STUD'+str(rod)]['scanner'][3::4]
        for k in paths:
            pt=np.array(k['path'])
            rho=np.hypot(pt[:,0]-x,pt[:,1]-y)
            delta=np.maximum(0,np.maximum(z-extra-pt[:,2],pt[:,2]-(z+200+extra)))
            ds=np.linalg.norm(np.diff(pt,axis=0),axis=1).max()
            g=(np.hypot(rho,delta)-k['od']/2-2.-.5*ds).min()
            best=min(best,float(g))
    assert best>0
    return best
if __name__=='__main__':
    s=sections()
    out=dict(plane_order_motor_to_cap=s,dimensions='mm',total=sum(v for _,v in s),
        p=[.1,1,50,99,99.9],nominal_balanced_tip=round(margin(200,191,.5,.5,3.2,3.2)/2,4),
        assumptions='Rod batch uniform ±0.35 mm plus ±0.15 independent. Washers 0.45–0.55 and nuts 3.05–3.30 mm. Four columns share Z scale and common slabs. Dry fit only. No adhesives in the clamping planes. No material compression or creep. Stress cases, not probabilities for real parts.',
        scenarios=[trial(fitted=f,stock=L)for L in [200,205]for f in [False,True]],
        min_rod_to_cable_gap={L:lead_clearance(L)for L in [200,205]})
    assert np.isclose(out['nominal_balanced_tip'],.8)
    for case in out['scenarios']:
        print(case['stock_mm'],case['scale_sigma'],case['worst_balanced_tip_p'],case['insufficient_full_nut_height'],case['under_one_full_pitch'])
    print(out['min_rod_to_cable_gap'])
    (D/'results/tie-stack.json').write_text(json.dumps(out,indent=2)+'\n')
    t=D.parent/'console/ties.csv'
    if not t.exists():
        with t.open('x',newline='')as f:
            w=csv.writer(f);w.writerow(FIELDS)
            for k in ('UL','UR','LL','LR'):w.writerow([k]+['']*6)
