"""Small-grid single-point spin-echo reconstruction. Units are mm, mT/m, us."""
from __future__ import annotations
from dataclasses import dataclass,asdict
import numpy as np
from instrument import projection_times

GAMMA=42_577_478.
@dataclass(frozen=True)
class Grid:
    angles:int=12
    radial:int=13
    axial:int=1
    fov:float=24.
    fovz:float=24.
    gt:float=-6.17
    ga:float=7.85
    transverse_x:float=.36
    axial_origin:float=.992
    steps:float=4075.77
    direction:int=1
    def encode(self,tau):
        if not (1<=self.angles<=128 and self.direction in (-1,1) and 3500<=self.steps<=4600):
            raise ValueError('Check rotation parameters')
        ts=projection_times(self.radial,self.fov,self.gt)
        az=projection_times(self.axial,self.fovz,self.ga)
        if max(abs(ts).max(),abs(az).max())>tau-420:
            raise ValueError('Gradient would overlap an RF pulse. Reduce counts or increase tau up to 2600 us.')
        positions=np.rint(np.arange(self.angles)*self.steps/(2*self.angles)).astype(int)
        return ts,az,positions
    def coordinates(self,tau):
        t,a,steps=self.encode(tau)
        theta=self.direction*2*np.pi*steps/self.steps
        # The sample turns about +Z. Apply the inverse rotation to the fixed
        # laboratory gradient to express it in the frame of the rotating object.
        k=GAMMA*t*1e-12
        kx=(self.gt*np.sin(theta)+self.transverse_x*np.cos(theta))[:,None]*k
        ky=(self.gt*np.cos(theta)-self.transverse_x*np.sin(theta))[:,None]*k
        kz=GAMMA*a*self.ga*1e-12
        return kx,ky,kz
    @property
    def shape(self):return (self.angles,self.axial,self.radial)
    def order(self,tau):
        ts,az,pos=self.encode(tau)
        # Each projection starts at its origin, then alternates +/- near the centre.
        pairs=sorted(((i,j)for i in range(len(az))for j in range(len(ts))),
            key=lambda ij:(int(ts[ij[1]])**2+int(az[ij[0]])**2,ij))
        for angle,q in enumerate(pos):
            for i,j in pairs:
                yield angle,i,j,int(ts[j]),int(az[i]),int(q)

def corrected_kspace(k,g,tau,phase_ref=None):
    k=np.asarray(k,complex)
    if k.shape!=g.shape:raise ValueError((k.shape,g.shape))
    if not np.all(np.isfinite(k)):raise ValueError('Missing shots. A partial scan is retained, never silently zero-filled.')
    ref=k[:,g.axial//2,g.radial//2] if phase_ref is None else np.asarray(phase_ref)
    if np.any(np.abs(ref)<=np.finfo(float).eps):raise ValueError('Empty phase reference')
    kz=g.coordinates(tau)[2]
    return k*np.exp(-1j*np.angle(ref)[:,None,None])*np.exp(2j*np.pi*kz[None,:,None]*g.axial_origin)

def reconstruct(k,g,tau,n=None,window=.35,phase_ref=None):
    """Density-compensated adjoint with angular ramp, rectangular z encoding.
    Returned array is [z,y,x], with y increasing upward. No neural or learned prior.
    For one angle the result is [z,1,t], integrated in the other direction.
    """
    kc=corrected_kspace(k,g,tau,phase_ref)
    kx,ky,kz=g.coordinates(tau)
    n=n or g.radial
    if not 0<=window<=1:raise ValueError('window must be in [0,1]')
    def taper(m):return (1.-window)+window*np.hanning(m+2)[1:-1]
    z=(np.arange(g.axial)-g.axial//2)*g.fovz/g.axial
    x=(np.arange(n)-n//2)*g.fov/n
    zs=np.exp(2j*np.pi*z[:,None]*kz[None,:])*taper(g.axial)/g.axial
    proj=np.einsum('zr,art->zat',zs,kc,optimize=True)
    if g.angles==1:
        radial_gain=np.linalg.norm([g.gt,g.transverse_x])/abs(g.gt)
        kr=GAMMA*g.encode(tau)[0]*g.gt*1.e-12*radial_gain
        v=proj[:,0,:]@(np.exp(2j*np.pi*kr[:,None]*x)*taper(g.radial)[:,None]/g.radial)
        return v[:,None,:]
    if g.radial==1:raise ValueError('More than one angle needs transverse encoding')
    xx,yy=np.meshgrid(x,x)
    rr=np.arange(g.radial)-g.radial//2
    ramp=np.abs(rr).astype(float)
    # Central disk has area pi*(dk/2)^2 compared with each annulus of width dk.
    ramp[rr==0]=.25
    weights=ramp*taper(g.radial)*np.pi/(g.radial*g.radial*g.angles)
    out=np.zeros((g.axial,n*n),complex)
    for a0 in range(0,g.angles,6):
        sl=slice(a0,a0+6)
        mat=np.exp(2j*np.pi*(kx[sl,:,None]*xx.ravel()+ky[sl,:,None]*yy.ravel()))
        out+=((proj[:,sl]*weights).reshape(g.axial,-1)@mat.reshape(-1,n*n))
    return out.reshape(g.axial,n,n)

def save_view(path,volume,g,title,origin='measured',zero_floor=False):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    cm=LinearSegmentedColormap.from_list('echo',['#081317','#253a44','#9aafb0','#fcfbed'])
    nz,ny,nx=volume.shape
    if ny==1 and nz>1:
        fig,ax=plt.subplots(1,1,figsize=(5.4,5.6),facecolor='#f6f7f5')
        view=volume.real[:,0,:]
        if nx==1:
            z=(np.arange(nz)-nz//2)*g.fovz/nz
            ax.plot(z,view[:,0],color='#157771',marker='o',ms=4,lw=2)
            ax.axhline(0,color='#162a2e',lw=.6)
            ax.set_xlabel('Axial position (mm)')
            ax.set_ylabel('Signal')
        else:
            peak=max(float(np.max(view)),1e-9)
            ax.imshow(view,origin='lower',extent=(-g.fov/2,g.fov/2,-g.fovz/2,g.fovz/2),
                      cmap=cm,vmin=0 if zero_floor else -.10*peak,vmax=peak,interpolation='nearest')
            ax.set_aspect('equal')
            ax.set_xlabel('Transverse position (mm)')
            ax.set_ylabel('Axial position (mm)')
        for q in ax.spines.values():q.set_visible(False)
        fig.suptitle(title,fontsize=15,y=.97,color='#162f36')
        fig.text(.5,.022,f'{origin}    ·    single view    ·    {nx} transverse × {nz} axial',ha='center',color='#315459',fontsize=8)
        fig.tight_layout(rect=(0,.06,1,.95))
        fig.savefig(path,dpi=200,facecolor=fig.get_facecolor(),bbox_inches='tight')
        plt.close(fig)
        return
    cols=min(nz,5)
    rows=(nz+cols-1)//cols
    fig,axes=plt.subplots(rows,cols,squeeze=False,figsize=(max(5,2.4*cols),max(4,2.4*rows+1.35)),facecolor='#f6f7f5')
    vr=volume.real
    vmax=max(float(np.max(vr)),1e-9)
    for i,ax in enumerate(axes.flat):
        if i>=nz:ax.axis('off');continue
        if ny>1:
            ax.imshow(vr[i],origin='lower',extent=(-g.fov/2,g.fov/2,-g.fov/2,g.fov/2),cmap=cm,vmin=0 if zero_floor else -.10*vmax,vmax=vmax,interpolation='nearest')
            ax.set_aspect('equal')
            ax.set_xticks([]);ax.set_yticks([])
        else:
            x=(np.arange(nx)-nx//2)*g.fov/nx
            ax.plot(x,vr[i,0],color='#157771',marker='o',ms=3,lw=2)
            ax.axhline(0,color='#162a2e',lw=.6)
            ax.set_xlabel('Position (mm)')
        for q in ax.spines.values():q.set_visible(False)
        ax.set_title('Integrated depth' if nz==1 else f'{(i-nz//2)*g.fovz/nz:+.1f} mm',fontsize=10,color='#254948')
    fig.suptitle(title,fontsize=14,color='#162f36',y=.97)
    fig.text(.5,.015,f'{origin}    ·    {g.angles} angles    ·    {g.radial} radial × {g.axial} axial samples    ·    {g.fov:g} mm field',ha='center',color='#315459',fontsize=8)
    fig.tight_layout(rect=(0,.06,1,.95))
    fig.savefig(path,dpi=200,facecolor=fig.get_facecolor(),bbox_inches='tight')
    plt.close(fig)


