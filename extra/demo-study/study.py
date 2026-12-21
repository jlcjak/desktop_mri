"""Offline screening with artificial produce geometries. No device I/O."""
from pathlib import Path
import numpy as np,json,sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'engineering'),str(D.parent/'leaf-study'),str(D.parent/'console')]
from refine import Inverse
import echo
from imaging import Grid,reconstruct
from scipy.optimize import brentq
g=Grid(angles=16,radial=13,axial=15,fov=20)
tau=1800
names=['raspberry','olive','pepper','solid','cucumber']
def density(x,y,z,name):
    # All shapes are hypotheses, positions in mm. z increases toward the open end.
    phi=np.arctan2(y,x)
    r=np.hypot(x,y)
    if name in ['raspberry','solid']:
        core=np.hypot(x-.3,y+.15)
        rind=6.18*(1+.024*z)*np.maximum(0,1-((z-.4)/7.6)**2)**.31
        bumps=.19*np.cos(phi*11+.5*np.sin(z))+.16*np.cos(z*2.7+.35*np.sin(phi*11))
        live=(r<rind+bumps)&(z<6.9)&(z> -7.2)
        hole=(core<3.52*(1+.021*z)*np.sqrt(np.clip((z+4.15)/2.55,0,1)))&(z>-4.15)
        return .74*live*(1+bumps*.18)*(~hole if name=='raspberry' else 1.)
    if name=='olive':
        outer=(x/6.5)**2+(y/6.15)**2+(z/8.0)**2<1.
        stone=((x-.4)/3.35)**2+((y+.22)/3.15)**2+((z+.55)/5.65)**2<1.
        return .74*outer*np.where(stone,.16,1.)
    if name=='pepper':
        r0=r*(1+.076*np.cos(phi*3+.25*z))
        outer=5.8*np.sqrt(np.clip(1-((z-1.6)/9.3)**2,0,1))
        wall=(r0<outer)&(z<7.3)
        core=(r0<outer-1.63)&(z<5.7)&(z>-5.2)
        rib=(x>1.3)&(abs(y-.1*z)<1.1)&(z>-3.)
        return .76*wall*(~core|rib)
    if name=='cucumber':
        return .82*((r<6.35)&(abs(z)<7.1)&~((np.hypot(x-.93,y)<3.2)&(z>-2.8)))
    raise KeyError
def sample(name,pitch):
    t=np.arange(-32,33)*pitch
    x,y,z=np.meshgrid(t,t,t,indexing='ij')
    q=density(x,y,z,name)
    a=q>0
    return np.stack((x[a],y[a],z[a]),axis=1),q[a]*pitch**3/1000.,np.full(a.sum(),.8),np.full(a.sum(),.055)
def widths(sigma):
    kx,ky,kz=g.coordinates(tau)
    f2=(kx*kx+ky*ky)[:,None,:]+kz[None,:,None]**2
    def peak(axis,p):
        k=np.exp(-2j*np.pi*(p*axis+kz[None,:,None]*g.axial_origin)-2*np.pi**2*sigma**2*f2)
        return abs(reconstruct(k,g,tau,n=1,window=.73)[7,0,0])
    return [2*brentq(lambda p:peak(a,p)-peak(a,0)/2,0,3) for a in (kx[:,None,:],ky[:,None,:],kz[None,:,None])]
def run(lab,name,plan='overnight'):
    echo.specimen=sample
    grid,delay=(g,tau) if plan=='overnight' else (Grid(angles=12,radial=13,axial=1,fov=20),1800)
    k,k1,m=echo.simulate(lab,name,grid,delay,6,.75,41,170,True,.26,626)
    np.savez_compressed(D/(name+'-'+plan+'.npz'),pack=k,sampled=k1,meta=json.dumps(m))
    print(name,plan,m['min_minutes'],m['central_SNR_median'],m['equiv_ml'],flush=True)
if __name__=='__main__':
    print(widths(0),widths(.55),flush=True)
    l=echo.Laboratory()
    for name in names:
        for plan in ['overnight','quick']:run(l,name,plan)
