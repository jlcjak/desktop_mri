#!/usr/bin/env python3
"""Offline axial A/B/A comparison for a single fixed view, after water and blank echoes.
Record three complete matched scans with at least four pairs per point. Place
the *same* sealed tube at A toward the motor, B toward the cap, then back at A.
Do not rotate it. A phase difference measures signal-weighted response and can
underestimate a physical translation. No USB activity or automatic adjustment.
"""
import json, argparse
from pathlib import Path
from dataclasses import asdict
import numpy as np
from imaging import Grid,reconstruct
from instrument import spatial_iq
from verify_capture import check,reduce_run,pairs,sem

def compare(g,tau,q,se):
    if g.angles!=1 or g.radial!=1 or g.axial<3:
        raise ValueError('Expected stationary axial profiles with one radial point')
    q=np.asarray(q,complex)
    se=np.asarray(se,float)
    if q.shape!=(3,*g.shape) or se.shape!=q.shape or not(np.all(np.isfinite(q))and np.all(np.isfinite(se))and np.all(se>=0)):
        raise ValueError('Missing or inconsistent A/B/A data')
    mid=g.axial//2
    pk=g.coordinates(tau)[2][mid+1]
    sel=(slice(None),0,slice(mid-1,mid+2),0)
    d=q[sel]
    s=se[sel]
    if np.min(abs(d))<1.e-10 or np.min(s)<=0:raise ValueError('No central response or repeat estimate')
    ratio=abs(d)/s
    # The phase of +k minus -k cancels any constant receiver phase.
    # A shift dz gives -4*pi*k*dz when the sensitivity is uniform.
    z=d[:,2]*d[:,0].conj()
    z/=abs(z)
    def shift(a,b):return float(-np.angle(a*np.conj(b))/(4*np.pi*pk))
    kscale=1./(4*np.pi*abs(pk))
    uncertainty=kscale*np.sqrt(np.sum((1/ratio[:,[0,2]])**2,axis=1))
    first=shift(z[1],z[0]);second=shift(z[1],z[2])
    closure=shift(z[2],z[0])
    dz=shift(z[1],(z[0]+z[2])*.5)
    err=float(np.sqrt(uncertainty[1]**2+.25*(uncertainty[0]**2+uncertainty[2]**2)))
    repeat_err=float(np.hypot(uncertainty[0],uncertainty[2]))
    flags=[]
    if np.min(ratio)<3:flags.append('Weak first harmonic or central echo')
    if abs(closure)>max(1.5,2*repeat_err):flags.append('A did not repeat within the screening tolerance')
    if max(abs(first),abs(second),abs(closure))>.85/(4*abs(pk)):flags.append('Near phase wrap. Use a smaller move.')
    if first*second<=0:flags.append('Outward and return moves disagree')
    if abs(dz)<3*err:flags.append('Contrast below three propagated standard errors')
    if dz<0:flags.append('Opposite sign. Check coordinate orientation and gradient polarity.')
    return dict(response_mm=dz,first_mm=first,second_mm=second,return_error_mm=closure,
                response_error_estimate_mm=err,return_error_estimate_mm=repeat_err,
                min_central_amplitude_over_sem=float(np.min(ratio)),unambiguous_half_range_mm=1/(4*abs(pk)),
                warnings=flags)
def read(directory):
    summary=check(directory)
    if summary['task']!='scan' or summary['source']!='hardware':
        raise ValueError('Use three original hardware scan directories')
    if summary['max_detector']>=3850 or summary['max_clipped']>.002:
        raise ValueError('Overload or clipping. Stop and investigate.')
    a,data,source=reduce_run(directory)
    g=Grid(**{k:a[k]for k in asdict(Grid())})
    if a['pairs']<4 or g.angles!=1 or g.radial!=1 or g.axial<3:
        raise ValueError('Use one stationary axial view with at least four pairs')
    stride=a['pairs']*2
    q=np.zeros(g.shape,complex);s=np.zeros(g.shape)
    for j,(b,y,x,*_)in enumerate(g.order(a['tau'])):
        pair=pairs(a,data[j*stride:(j+1)*stride])
        q[b,y,x]=spatial_iq(pair.mean())
        s[b,y,x]=sem(pair)
    return g,{k:a[k] for k in ('tau','tr','pairs','hz','pulse','span','offset','window')},q,s
def analyze(folders):
    if len({Path(d).resolve() for d in folders})!=3:raise ValueError('Record a fresh return to A')
    runs=[read(f)for f in folders]
    g,args=runs[0][:2]
    if any((v,h)!=(g,args) for v,h,*_ in runs):raise ValueError('Match scan settings including frequency')
    result=compare(g,args['tau'],[r[2]for r in runs],[r[3]for r in runs])
    result.update(origin='hardware',settings=args,geometry=asdict(g))
    result['profiles']=[reconstruct(q,g,args['tau'],window=args['window']).real.ravel().tolist()for _,_,q,se in runs]
    result['axis_mm']=((np.arange(g.axial)-g.axial//2)*g.fovz/g.axial).tolist()
    return result
if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__)
    app.add_argument('folders',type=Path,nargs=3,metavar='CAPTURE')
    app.add_argument('--out',type=Path)
    try:
        args=app.parse_args()
        result=analyze(args.folders)
        if args.out:
            with args.out.open('x')as file:json.dump(result,file,indent=2,allow_nan=False)
        for k in ('response_mm','response_error_estimate_mm','return_error_mm','min_central_amplitude_over_sem'):
            print(k,'%.3f'%result[k])
        print('Apparent axial response, uncalibrated. Compare to the empty control and the physical movement.')
        if result['warnings']:
            print('Hold. '+' / '.join(result['warnings']))
            raise SystemExit(1)
        print('Repeatable signed response in this comparison. Confirm by an independent repeat.')
    except (OSError,ValueError,TypeError,KeyError)as e:app.error(str(e))

