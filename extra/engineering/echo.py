"""Voxellated rotating-sample, phase-cycled spin-echo model.
The display case, nominal hardware and one imperfect pack are independent.
Units mm, us, Hz. No measured scanner data. Run plate.py first.
"""
from pathlib import Path
import numpy as np
from scipy.special import ellipk,ellipe
from scipy.ndimage import map_coordinates
from dataclasses import asdict,replace
import sys,json,time,math,argparse
from magnet import GAMMA,BR,cubes,dipoles,geometry,perturbations,probes
from gradient import pair,entire
from plate import area
from radio import chain,sensitivity
from specimen import specimen,phantom
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'console'))
from imaging import Grid,reconstruct,corrected_kspace
out=here/'results'
plates=json.loads((out/'gradient-pulses.json').read_text())
ref_f=1536509.
rel=chain(ref_f)

def rf_field(x):
    """16 circular loops on the winding centres. Smooth on axis, perpendicular
    B1 magnitude and phase, relative to coil centre. B0 aligned to +x.
    """
    a=.0154
    x=x*.001
    r=np.hypot(*x[:,:2].T)[:,None]
    z=x[:,2:3]-.0016*(np.arange(16)-7.5)
    s=(a+r)**2+z**2
    p=4*a*r/s
    K,E=ellipk(p),ellipe(p)
    n=2e-7/np.sqrt(s)
    Bz=(n*(K+(a*a-r*r-z*z)*E/((a-r)**2+z*z))).sum(1)
    Br=(n*z/np.maximum(r,1e-14)*(-K+(a*a+r*r+z*z)*E/((a-r)**2+z*z))).sum(1)
    By=Br*x[:,1]/np.maximum(r[:,0],1e-12)
    return (Bz+1j*By)/sensitivity()
def selected():
    """Choose the pack with median spread, independently of image quality."""
    positions,_,m=geometry()
    obs=probes(8,8)
    base=cubes(obs)-dipoles(positions,m,obs)
    packs=list(perturbations())
    span=np.array([np.ptp(np.linalg.norm(base+dipoles(p,k,obs),axis=1))*GAMMA for p,k in packs])
    i=int(np.argsort(span)[len(span)//2])
    return packs[i],dict(index=i,count=len(packs),seed=4450,span_Hz=span[i],q_Hz=np.percentile(span,[10,50,90]).tolist())
class Laboratory:
    def __init__(self,z_extent=13):
        # interpolate analytic fields on a stationary lattice. No rotation of images.
        low=np.array([-10,-10,-z_extent])
        coords=[np.arange(q,-q+1) for q in low]
        mesh=np.meshgrid(*coords,indexing='ij')
        p=np.stack([m.ravel() for m in mesh],1).astype(float)
        self.low=low; self.shape=mesh[0].shape
        (a,m),self.variation=selected()
        self.pack=(a,m)
        k,_,v=geometry()
        ideal=cubes(p)
        err=dipoles(a,m,p)-dipoles(k,v,p)
        # Keep finite-cube nominal. Magnitude includes transverse perturbations.
        self.f=np.array([np.linalg.norm(ideal,axis=1),np.linalg.norm(ideal+err,axis=1)]).reshape((2,*self.shape))*GAMMA
        self.gt=self.coil(p,'T').reshape(self.shape)
        self.ga=self.coil(p,'A').reshape(self.shape)
        self.b1=rf_field(p).reshape(self.shape)
        self.centres=self.f[(slice(None),*tuple(-low))]
    @staticmethod
    def coil(p,n):
        return np.concatenate([pair(n,p[i:i+500],traces=entire(n))[:,0]*GAMMA for i in range(0,len(p),500)])
    def evaluate(self,q,rough):
        x=(q-self.low).T
        assert np.all(x>=0) and np.all(x.T<np.array(self.shape)-1)
        def f(a):return map_coordinates(a,x,order=3)
        return f(self.f[int(rough)]),f(self.gt),f(self.ga),f(self.b1)
    def verify(self):
        z=10.65 if self.low[2]==-13 else 15.72
        pts=np.random.default_rng(945).uniform([-7.6,-7.6,-z],[7.6,7.6,z],(500,3))
        pts=pts[np.linalg.norm(pts[:,:2],axis=1)<7.75]
        s,_,v=geometry()
        exact=cubes(pts)
        measured={}
        for i in [0,1]:
            B=exact+i*(dipoles(*self.pack,pts)-dipoles(s,v,pts))
            expected=(np.linalg.norm(B,axis=1)*GAMMA,self.coil(pts,'T'),self.coil(pts,'A'),rf_field(pts))
            observed=self.evaluate(pts,i)
            err=np.array([np.max(abs(a-b)) for a,b in zip(expected,observed)])
            measured[str(i)]=err.tolist()
            assert np.all(err<np.array([10,12,12,.003])),err
        return measured

def rotate_lab(points,angle,rough):
    cs,sn=np.cos(angle),np.sin(angle)
    return points@np.array([[cs,sn,0],[-sn,cs,0],[0,0,1]])+(
           np.array([.055*np.sin(2*angle),-.26+.045*np.cos(angle),.15]) if rough else 0.)
def pulse(f1,delta,width,phase):
    """Negative right-hand Bloch rotation. Arrays over isochromats.
    The input coordinate named z here is the longitudinal magnetization.
    """
    norm=np.hypot(f1,delta)
    a=2*np.pi*norm*width*1e-6
    x=f1/norm*np.cos(phase);y=f1/norm*np.sin(phase);z=delta/norm
    c=np.cos(a);s=np.sin(a);v=1-c
    return ((c+x*x*v,x*y*v+z*s,x*z*v-y*s),
            (x*y*v-z*s,c+y*y*v,y*z*v+x*s),
            (x*z*v+y*s,y*z*v-x*s,c+z*z*v))
def reduced(r):
    # For R acting on (mx,my,mz), collect coefficients of m+, m-, mz and new mz.
    u=r[0][0]+1j*r[1][0];v=r[0][1]+1j*r[1][1]
    return (u-1j*v)/2,(u+1j*v)/2,r[0][2]+1j*r[1][2],r[2][0]-1j*r[2][1],r[2][2]

def model_fields(lab,p,a,rough):
    f,t,b,rf=lab.evaluate(rotate_lab(p,a,rough),rough)
    # Assume the assembled stack has been tuned to the centre, with a residual
    # shift in the stressed case. No shim gradient or measured regridding.
    df=f-lab.centres[int(rough)]+(155. if rough else 0.)
    return df,t,b,rf
def phase_table(freq,us,axis):
    impulse=area(us,plates[axis])
    return np.exp(-2j*np.pi*1e-6*np.outer(impulse,freq))
def simulate(lab,name,g,tau=1900,pairs=2,tr=.6,width=41,span=50,rough=False,pitch=.38,seed=626):
    """Full pulse rotations, spoiled between TRs, no diffusion or conductive shielding.
    Model retains the previous longitudinal state and evaluates both phase steps
    in the actual order. A spin contributes one complex datum per shot at TE.
    """
    pts,weight,t1,t2=specimen(name,pitch)
    rng=np.random.default_rng(seed)
    ts,az,pos=g.encode(tau)
    # Actual motor offsets from the trial with lined journals, interpolated on
    # command steps at settled stops. Open-loop placement is uncertain.
    motor=np.load(out/'movement.npz')
    last=np.r_[np.flatnonzero(np.diff(motor['on'])>0),len(motor['on'])-1]
    u=np.r_[0,motor['half_steps'][last]]
    v=np.r_[0,motor['barrel'][last]-motor['barrel'][0]]
    nominal=g.direction*2*np.pi*pos/g.steps
    angles=g.direction*np.interp(pos,u,v) if rough else nominal
    scale=chain(lab.centres[int(rough)])
    per_ml=scale['adc_mVpeak_ml']
    sigma=scale['adc_rms_mV_50us']*np.sqrt(50/span)
    data=np.zeros(g.shape,dtype=complex)
    snr=sigma/np.sqrt(2*pairs)
    pre=tau-1.5*width
    post=tau-width
    E1=np.exp(-pre*1e-6/t1)
    E2=np.exp(-pre*1.e-6/t2)
    recovery=np.exp(-(tr-(tau+1.5*width)*1e-6)/t1)
    E2post=np.exp(-post*1e-6/t2)
    z=np.ones_like(weight)
    order=[(i,j)for k,i,j,*_ in g.order(tau) if not k]
    bw=[];b1=[]
    for k,angle in enumerate(angles):
        if k:z=1+(z-1)*np.exp(-.60/t1)
        df,t,b,rf=model_fields(lab,pts,angle,rough)
        bw.append(np.ptp(df))
        b1.append([np.min(abs(rf)),np.max(abs(rf))])
        f1=abs(rf)*.25e6/scale['t90_us']
        phase=np.angle(rf)
        r90=pulse(f1,df,width,phase)
        r180=pulse(f1,df,2*width,phase+np.pi/2)
        q1,q2,q3,q4,q5=reduced(r180)
        transverse=(r90[0][2]+1j*r90[1][2])*E2*np.exp(-2j*np.pi*df*pre*1.e-6)
        longitudinal=r90[2][2]*E1
        after=weight*rf.conj()*np.sinc(df*span*1.e-6)*np.exp(-2j*np.pi*df*post*1.e-6)*E2post*per_ml
        # The signed gradient area encodes before (negative) or after (positive)
        # the 180-degree pulse. Only the finite gradient areas are used here.
        tpre=phase_table(t,np.maximum(-ts,0),'T')
        apre=phase_table(b,np.maximum(-az,0),'A')
        tpost=phase_table(t,np.maximum(ts,0),'T')
        apost=phase_table(b,np.maximum(az,0),'A')
        Z0=1-recovery+recovery*q5*(1-E1)
        Z1=recovery*q5*longitudinal
        pre_dm=q3*longitudinal
        for i,j in order:
            m=transverse*tpre[j]*apre[i]
            w=q1*m+q2*m.conj()
            Zs=recovery*(q4*m).real
            # m_z following a positive or negative excitation is affine. Sum
            # over repeated pairs in closed form to avoid artificial spin resets.
            ap=Z1+Zs;am=Z1-Zs
            a=ap*am;equil=Z0*(1+am)/(1-a)
            c=a**pairs
            zp=equil+(z-equil)*(1-c)/(pairs*(1-a))
            zm=Z0+ap*zp
            z=equil+(z-equil)*c
            y=.5*((w+pre_dm)*zp+(w-pre_dm)*zm)
            data[k,i,j]=(after*y*tpost[j]*apost[i]).sum()
    assert np.isfinite(data).all() and np.max(np.abs(z))<=1.00001
    noise=snr*(rng.normal(size=g.shape)+1j*rng.normal(size=g.shape))
    noisy=data+noise
    meta=dict(name=name,T1_range_s=[float(t1.min()),float(t1.max())],T2_range_s=[float(t2.min()),float(t2.max())],pitch_mm=pitch,spins=len(pts),equiv_ml=weight.sum(),envelope_ml=len(pts)*pitch**3/1e3,
              g=asdict(g),tau=tau,pairs=pairs,tr=tr,width=width,span=span,rough=rough,noise_seed=seed,
              centre_Hz=lab.centres[int(rough)],linewidth_span_Hz=[min(bw),max(bw)],B1=[np.min(b1),np.max(b1)],
              adc_mV_ml=per_ml,sigma_mV_one_axis=snr,peak_mV=np.max(abs(data)),
              central_SNR_median=np.median(abs(data[:,g.axial//2,g.radial//2]))/snr,
              angular_error_deg_max=np.degrees(np.max(abs(nominal-angles))),
              min_minutes=np.prod(g.shape).item()*pairs*2*tr/60.)
    return data,noisy,meta
def ideal_projection(g,name,tau,n=101):
    """Sample a noise-free, perfectly linear Fourier field at the exact planned
    integer microsecond times. A direct, separated DFT avoids interpolation error.
    Returned volume density is in mL-equivalent per nominal voxel.
    """
    j=(np.arange(n)-n//2)*g.fov/n
    jz=(np.arange(n)-n//2)*g.fovz/n
    z,y,x=np.ogrid[:n,:n,:n]
    q=phantom(j[x],j[y],jz[z],name)[0]*1.e-3*g.fov**2*g.fovz/n**3
    kx,ky,kz=g.coordinates(tau)
    E=lambda v:np.exp(-2j*np.pi*v.ravel()[:,None]*j)
    transverse=np.einsum('qy,qx->qyx',E(ky),E(kx)).reshape(kx.size,n*n)
    axial=np.exp(-2j*np.pi*kz[:,None]*(jz+g.axial_origin))
    signal=(axial@q.reshape(n,-1))@transverse.T
    result=signal.reshape(g.axial,g.angles,g.radial).transpose(1,0,2)
    assert np.allclose(result[:,g.axial//2,g.radial//2],q.sum())
    return result,q
def interpolate_z(vol,n):
    """Periodic band-limited interpolation along z. Do not mistake for extra slices."""
    m=vol.shape[0]
    f=np.fft.fft(np.fft.ifftshift(vol,axes=0),axis=0)
    basis=np.exp(2j*np.pi*np.outer((np.arange(n)-n//2)/n,np.fft.fftfreq(m)*m))/m
    return (basis@f.reshape(m,-1)).reshape(n,*vol.shape[1:])
def hero():
    # A slow limiting case, at the edge of this sequencer's duration bounds.
    # Absolute proton equivalent is purposely illustrative for the synthetic leaf.
    g=Grid(angles=44,radial=27,axial=29)
    tau=2600
    k,rho=ideal_projection(g,'leaf',tau,n=137)
    n=121
    volume=interpolate_z(reconstruct(k,g,tau,n=n,window=.57),n)
    gallery=out/'ideal-volume.npz'
    np.savez_compressed(gallery,volume=volume.real.astype('f'),imaginary=volume.imag.astype('f'),
        density=rho.astype('f'),k=k,geometry=json.dumps(asdict(g)),tau=tau,
        origin='Ideal, simulated. Linear gradients and noiseless quadrature samples. Interpolated display.')
    twin=np.flip(np.conj(k),axis=(1,2))
    print("Ideal case",g.shape,"nominal pitch",g.fov/g.radial,g.fovz/g.axial,"mm",float(np.max(abs(twin-k))),
          "conjugate error",np.max(abs(volume.imag)),"imaginary component",flush=True)
    assert np.allclose(twin,k,atol=2e-6) and np.max(abs(volume.imag))<1.e-7
    return gallery
def unit_tests():
    T=np.array([.25e6/41])
    r=pulse(T,np.zeros(1),41,0)
    v=pulse(T,np.zeros(1),82,np.pi/2)
    assert np.allclose([e[2].item() for e in r],[0,1,0])
    assert np.allclose(np.array(v)[:,:,0],np.diag([-1,1,-1]),atol=1e-10)
    r0=reduced(v)
    assert np.allclose([a.item() for a in r0],[0,-1,0,0,-1])
    # Round-trip an exact point through the same sign conventions as the phase cycle.
    rng=np.random.default_rng(535)
    for s in [-1,1]:
        a=Grid(angles=15,radial=13,axial=9,direction=s)
        kx,ky,kz=a.coordinates(1900)
        x,y,z=4.,-2.,a.fovz/a.axial
        k=np.exp(-2j*np.pi*((x*kx+y*ky)[:,None,:]+(z+a.axial_origin)*kz[None,:,None]))
        v=reconstruct(k,a,1900,n=48).real
        assert np.unravel_index(np.argmax(v),v.shape)==(5,20,32)
    print("Pulse rotations and both rotation senses checked.")
if __name__=='__main__':
    unit_tests()
    hero()
