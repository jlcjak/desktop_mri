#!/usr/bin/env python3
"""Optional six-face extension to sort_cubes.py, using the same single-axis probe.
Only suitable for repeatable centre readings at equal standoff on isolated
cubes. The unmeasured mean field, fitted position error and surroundings still
matter. The relative vectors assume cube symmetry.
"""
from pathlib import Path
import numpy as np
import csv, argparse
from sort_cubes import read,locations

FACES=['+Z','+Y','-Z','-Y']
COLUMNS=['id','north_mT','south_mT','plus_y_mT','minus_y_mT','plus_z_mT','minus_z_mT']

def readings(file):
    ids,strength=read(file)
    with open(file,encoding='utf-8-sig',newline='')as f:rows=list(csv.DictReader(f))
    if not set(COLUMNS)<=set(rows[0]):raise ValueError('Expected '+', '.join(COLUMNS))
    raw=np.array([[float(r[k])for k in COLUMNS[3:]]for r in rows])
    if not np.all(np.isfinite(raw)):raise ValueError('Incomplete measurements')
    orth=(raw[:,::2]-raw[:,1::2])/2.
    mismatch=abs(raw[:,::2]+raw[:,1::2])/strength[:,None]
    if np.max(mismatch)>.025:raise ValueError('Inconsistent opposite faces. Recheck '+ids[np.argmax(mismatch.max(1))])
    if np.max(abs(orth/strength[:,None]))>.12:raise ValueError('Large transverse readings. Check axis, alignment and centring')
    return ids,np.column_stack([strength,orth])

def options(measured):
    a=measured.copy()
    result=[a]
    for _ in range(3):
        a=a[:,[0,2,1]]*np.array([1,-1,1])
        result.append(a)
    return np.stack(result,axis=1)

def C():
    # Project local polarization perturbations onto the nominal central field.
    # Sensitivity of x field to (local +X,+Y,+Z) before rolling the cube.
    u=np.arange(12)*np.pi/6
    pt=np.array([(r*np.cos(t),r*np.sin(t),z)for z in (-8,-4,0,4,8)
                 for r in (0.,4.,8.) for t in (u if r else [0.])])
    pos,phi=locations()
    v=pt[:,None,:]-pos
    d=(v*v).sum(2)
    B=(3*v[:,:,:1]*v*(d**(-2.5))[:,:,None]-[1,0,0]*(d**(-1.5))[:,:,None])*1000/(4*np.pi)
    c=np.cos(phi);s=np.sin(phi)
    return np.stack([c*B[...,0]+s*B[...,1],c*B[...,1]-s*B[...,0],B[...,2]],2)

def choose6(measured,seed=423,trials=8):
    if len(measured)<64 or not np.all(np.isfinite(measured)) or np.min(measured[:,0])<=0:
        raise ValueError('Require at least 64 tested cubes in local coordinates')
    rng=np.random.default_rng(seed)
    q=measured/np.median(measured[:,0])
    merit=np.linalg.norm(q-[1,0,0],axis=1)
    pool=np.argsort(merit,kind='stable')[:64]
    coords=options(measured/measured[pool,0].mean())-[1,0,0]
    L=C()*(1.24*42577478.)
    L-=L.mean(axis=0)
    # With a fixed subset, start with different slot permutations. Optimise
    # rolls at one or two distinct locations simultaneously until no pair
    # can improve the mean square field. Gram matrix avoids trial scans.
    rows=np.arange(64)
    r=np.repeat(rows,4)
    j=np.arange(256)
    mask=r[:,None]==r[None,:]
    best=np.inf
    for _ in range(trials):
        assignment=rng.permutation(pool)
        opt=np.einsum('rka,kba->kbr',L,coords[assignment]).reshape(256,-1)
        H=opt@opt.T
        diag=np.diag(H)
        state=rows*4+rng.integers(0,4,64)
        for rep in range(90):
            a=state[r]
            grad=H[:,state].sum(1)
            de=diag+diag[a]-2*H[j,a]+2*(grad-grad[a])
            dej=H[:,state][:,r]
            matrix=H-(dej+dej.T)+H[state][:,state][r][:,r]
            both=de[:,None]+de[None,:]+2*matrix
            both[mask]=np.inf
            i,k=np.unravel_index(both.argmin(),both.shape)
            if both[i,k]>=-1.e-7:break
            state[r[i]],state[r[k]]=i,k
        err=opt[state].sum(0)
        if err@err<best:result=assignment.copy(),state%4,float(np.ptp(err));best=err@err
    return result

def write(file,ids,values,assignment,roll):
    pos,phi=locations()
    with open(file,'x',newline='')as f:
        out=csv.writer(f)
        out.writerow(['ring_from_motor','slot','id','pole_mean_mT','north_deg','marked_face_toward_front','x_mm','y_mm','z_mm'])
        for k,u in enumerate(assignment):
            out.writerow([1+k//16,1+k%16,ids[u],round(values[u,0],4),round(np.rad2deg(phi[k]))%360,FACES[roll[k]],*np.round(pos[k],3)])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv',type=Path,help='CSV readings from all six faces')
    p.add_argument('--out',type=Path,default=Path('six-face-order.csv'))
    a=p.parse_args()
    ids,v=readings(a.csv)
    order,roll,estimate=choose6(v)
    write(a.out,ids,v,order,roll)
    print('Set aside',*sorted(set(ids)-set(ids[order])))
    print('Strength and vector contribution only, estimated Hz spread',round(estimate))
    print('Verify the mark facing +Z and the north direction independently at every pocket.')

