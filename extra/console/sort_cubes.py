#!/usr/bin/env python3
"""Assign already marked, intact magnet cubes to the four trays. Offline.
The model uses *relative* pole strengths measured with the same probe jig.
Only the strength component is compensated. Directions and positions are assumed.
The assignment file lists the outward-facing NORTH direction CCW from +x
as seen from +z. Measure field again after assembly.
"""
import numpy as np
from pathlib import Path
import csv, argparse
def read(file):
    with open(file,encoding='utf-8-sig',newline='') as f:raw=list(csv.DictReader(f))
    if len(raw)<64:raise ValueError('Need at least 64 tested cubes')
    ids=[row['id'].strip() for row in raw]
    values=np.array([[float(r['north_mT']),float(r['south_mT'])] for r in raw])
    if not all(ids) or len(set(ids))!=len(ids):raise ValueError('Each cube needs a distinct id')
    if not np.all(np.isfinite(values)) or np.any(values[:,0]<=0) or np.any(values[:,1]>=0):
        raise ValueError('Keep probe orientation fixed, N positive and S negative')
    scores=(values[:,0]-values[:,1])/2
    inconsistency=abs(values.sum(1))/scores
    if np.max(inconsistency)>.04:raise ValueError('Opposite face difference over four percent. Remeasure '+ids[int(inconsistency.argmax())])
    if np.max(abs(scores/np.median(scores)-1))>.10:
        raise ValueError('Recheck readings more than ten percent from the median before mixing batches')
    return np.array(ids),scores
def locations():
    theta=np.tile(np.arange(16)*np.pi/8,4)
    r=np.repeat([48.04,54.45,54.45,48.04],16)
    z=np.repeat([-41.8,-12.8,12.8,41.8],16)
    cube=np.column_stack([r*np.cos(theta),r*np.sin(theta),z])
    return cube,2*theta
def influence():
    # Dipolar 1 T perturbation around each ideal position over a 16x16 mm cylinder.
    a=np.arange(12)*np.pi/6
    probes=np.array([(r*np.cos(t),r*np.sin(t),z) for z in np.arange(-8,9,4) for r in (0.,4.,8.) for t in (a if r else [0.])])
    x,phi=locations()
    u=np.array([np.cos(phi),np.sin(phi),0*phi]).T
    dr=probes[:,None,:]-x
    r2=(dr**2).sum(2)
    B=(3*dr[:,:,0]*(dr*u).sum(2)*r2**(-2.5)-u[:,0]*r2**(-1.5))*1000/(4*np.pi)
    return B-B.mean(0)
def choose(values,seed=423):
    # Minimize field variance under pair swaps. 12 random restarts. Strongest
    # outliers are set aside. The median is unaffected by a common gain error.
    L=influence()
    pool=np.argsort(np.abs(values/np.median(values)-1),kind='stable')[:64]
    q=values/values[pool].mean()-1
    H=L.T@L
    diag=np.diag(H)
    d2=diag[:,None]+diag-2*H
    rng=np.random.default_rng(seed)
    best=np.inf
    for _ in range(12):
        order=rng.permutation(pool)
        for k in range(150):
            x=q[order]
            h=H@x
            change=x-x[:,None]
            dsq=2*change*(h[:,None]-h)+change**2*d2
            i,j=np.unravel_index(dsq.argmin(),dsq.shape)
            if dsq[i,j]>=-1.e-23:break
            order[i],order[j]=order[j],order[i]
        e=np.linalg.norm(L@q[order])
        if e<best:result=order.copy();best=e
    score=lambda o:round(float(np.ptp(L@q[o])*1.24*42577478),1)
    return result,[score(pool),score(result)]
def save(file,ids,values,result):
    pos,phi=locations()
    with open(file,'x',newline='') as f:
        out=csv.writer(f)
        out.writerow(['ring_from_motor','slot','id','pole_mean_mT','north_deg','x_mm','y_mm','z_mm'])
        for k,u in enumerate(result):
            out.writerow([1+k//16,1+k%16,ids[u],round(values[u],4),round(np.rad2deg(phi[k]))%360,*np.round(pos[k],3)])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv',type=Path,help='CSV columns id,north_mT,south_mT. Signed readings.')
    p.add_argument('--out',type=Path,default=Path('tray-order.csv'))
    a=p.parse_args()
    ids,scores=read(a.csv)
    best,est=choose(scores)
    save(a.out,ids,scores,best)
    print('Set aside',*sorted(set(ids)-set(ids[best])))
    print('Strength-only perturbation, edge-to-edge Hz before and after ordering (1.24 T scale)',*est)
    print('Verify the map and every polarity before fixing anything.')

