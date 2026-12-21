"""Odd-mode cross-section estimate. All dimensions in mm.

Finite-volume electrostatics with sharp copper corners and approximate rectangular
mask fill. The symmetry plane between opposite voltages is a virtual ground.
A centered trace can be included as an equipotential in the odd mode. A section
without ground edges is a useful conservative sensitivity check. No connector
model, launch discontinuities, losses or compliance claim.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
EPS0=8.8541878128e-12
C0=299792458.

def grid(seq,ds):
    return np.concatenate([np.linspace(a,b,max(int(np.ceil((b-a)/delta)),1),endpoint=False)
                           for a,b,delta in zip(seq,seq[1:],ds) if b>a]+[np.array([seq[-1]])])

def section(width=.8, pitch=1.9, guard=.18, middle=.2, height=1.51,
            copper=.035, mask=.015, er=4.4, erm=3.35, step=.018):
    l,r=(pitch-width)/2,(pitch+width)/2
    assert l>middle/2 and guard>0
    rg=r+min(guard,5); u=step
    x=grid([0,middle/2,l,r,rg,rg+.45,rg+2,rg+7],
           [u,u,u,u if guard<1 else .08,u*2,u*5,u*10])
    y=grid([-height,-min(height,.25),0,copper,copper+mask,.30,1,3,7],
           [u*3,u,u*.4,u*.38,u,u*2,u*5,u*12])
    X,Y=np.meshgrid(x,y)
    cu=(Y>=-1.e-9)&(Y<=copper+1.e-9)
    V=(cu&(X>=l-1.e-9)&(X<=r+1.e-9)).astype(float).ravel()
    ground=(X==0)|(Y==-height)|(cu&((X<=middle/2)|(X>=rg)))
    free=np.flatnonzero((~ground.ravel())&(V==0))
    I=np.arange(X.size).reshape(X.shape)
    a=np.r_[I[:,:-1].ravel(),I[:-1,:].ravel()]
    b=np.r_[I[:,1:].ravel(),I[1:,:].ravel()]
    dx=np.diff(x)[None,:];dy=np.diff(y)[:,None]
    def capacitance(bulk,surface):
        yy=(y[:-1]+y[1:])[:,None]/2
        e=np.where(yy<0,bulk,np.where(yy<copper+mask,surface,1.))
        g=e*dy/(2*dx); h=e*dx/(2*dy)
        w=np.r_[(np.pad(g,((0,1),(0,0)))+np.pad(g,((1,0),(0,0)))).ravel(),
                (np.pad(h,((0,0),(0,1)))+np.pad(h,((0,0),(1,0)))).ravel()]
        A=coo_matrix((np.r_[w,w,-w,-w],(np.r_[a,b,a,b],np.r_[a,b,b,a])),
                     shape=(V.size,V.size)).tocsr()
        val=V.copy()
        val[free]=spsolve(A[free,:][:,free],-(A@V)[free])
        return EPS0*(w@(val[a]-val[b])**2)
    air=capacitance(1.,1.)
    actual=capacitance(er,erm)
    return dict(ohms=2/(C0*np.sqrt(air*actual)),eeff=actual/air,
                delay_ps_mm=1e9*np.sqrt(actual/air)/C0)

if __name__=='__main__':
    for w in [.16,.42,.55,.65,.72,.80,.85,.9,1.00,1.10]:
        r=section(width=w,step=.022)
        print(f'{w:.2f} {r["ohms"]:5.1f} ohm  e_eff {r["eeff"]:.2f} delay {r["delay_ps_mm"]:.2f} ps/mm')

