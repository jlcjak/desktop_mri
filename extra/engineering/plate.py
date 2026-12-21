"""Trace-derived dynamics for a pair of opposed two-layer plates.
Use the same ngspice-checked DC loads, not a hard-coded ideal current driver.
All PCB centre lines in mm. Field and circuit equations in SI.
"""
import json
from pathlib import Path
import numpy as np
from gradient import entire, path3, grid, pair
from winding import width

OUT=Path(__file__).parent/'results'
def traces(axis,sign):
    return path3(entire(axis),sign)
def segments(path):
    d=np.diff(path,axis=0);l=np.linalg.norm(d,axis=1)
    k=l>1.e-7
    return path[:-1][k],d[k]/l[k,None],l[k]
def integral(first,second,rad=0.,n=28):
    """Neumann partial inductance with one coordinate integrated analytically.
    The transverse radius is a GMD approximation for collinear self terms.
    No eddy currents, hardware, ferromagnetic components or supply harness.
    Local wire across each two-pin port closes the path in this model.
    """
    p,u,l=segments(first);q,v,w=segments(second)
    # metres per mm. Dot products restrict the rectangular trace interactions.
    U=u@v.T
    i,j=np.where(abs(U)>1e-10)
    r=p[i]-q[j]
    g=U[i,j]
    proj=(v[j]*r).sum(1)
    sep=r-proj[:,None]*v[j]
    direction=u[i]-g[:,None]*v[j]
    square=(sep*sep).sum(1)
    delta=2*(sep*direction).sum(1)
    slope=np.maximum(0,(direction*direction).sum(1))
    # Thin-rectangle low-frequency spacing for self terms only.
    regularize=(square<1.e-16)&(slope<1.e-16)
    square+=np.where(regularize,rad**2,0.)
    lengths=w[j]
    x,b=np.polynomial.legendre.leggauss(n)
    result=0
    for s,k in zip(x,b):
        t=l[i]*(s+1)*.5
        a=np.sqrt(np.maximum(1e-22,square+t*(delta+t*slope)))
        b0=proj+g*t
        z=np.arcsinh((lengths-b0)/a)+np.arcsinh(b0/a)
        result+=.5*k*(l[i]*g*z).sum()
    return result*1.e-10
def matrix(order):
    paths=[];gmd=[]
    for n in 'TA':
        for s in (1,-1):
            p=traces(n,s)
            paths.append(np.vstack([p,p[0]]))
            gmd.append(.22313*(width(n,'B' if n=='A' else 'F')+.035))
    L=np.zeros((4,4))
    for j in range(4):
        for i in range(j+1):
            L[i,j]=L[j,i]=integral(paths[i],paths[j],gmd[i] if i==j else 0.,order)
    h=np.array([[1.,1.,0,0],[0.,0.,1.,-1.]])
    effective=h@L@h.T
    assert np.min(np.linalg.eigvalsh(L))>0.
    return L,effective
def resist(axis,copper=.035,T=20.,etch=0.,rho=1.724e-5):
    """Resistance of one plate including in-plane jumpers and plated via walls."""
    rho*=1+.00393*(T-20.)
    p=traces(axis,1); d=np.diff(p,axis=0)
    z=np.abs(d[:,0])
    length=np.linalg.norm(d[:,1:],axis=1)
    layer=np.where(p[:-1,0]>20,'F','B')
    W=np.array([width(axis,s)-etch for s in layer])
    # Copper annulus plating estimate 20 um. Drill .34 T or .45 A.
    via_d={'T':.34,'A':.45}[axis]
    via=np.pi*(via_d+.02)*.02
    return float((rho*(length/W/copper+z/via)).sum())
def params(axis,L_uH,vs=5.,copper=.035,temperature=20.,etch=0.,other_ohm=.138,vf=.37):
    # other_ohm = connectors, 4 wire traversals, switch, traces and supply path.
    r=resist(axis,copper,temperature,etch)
    R0={'T':2.2,'A':3.3}[axis]
    R=R0+2*r+other_ohm
    I=vs/R
    return dict(plate_ohm=r,ballast_ohm=R0,total_ohm=R,steady_A=I,L_uH=L_uH,
                tau_us=L_uH/R,decay_offset_A=vf/(R-.04),fall_tau_us=L_uH/(R-.04),max_ballast_W=I**2*R0)
def area(values,p):
    """Gradient impulse in ampere-microseconds, including a diode clamp.
    Differential equation L di/dt = -Vf - Roff i until i drops to zero.
    Reverse signs correspond to placing the positive pulse before refocusing.
    """
    t=np.abs(values);up=p['tau_us'];dn=p['fall_tau_us']
    c=p['decay_offset_A']
    imax=p['steady_A']*(-np.expm1(-t/up))
    tfall=dn*np.log1p(imax/c)
    return np.sign(values)*(p['steady_A']*t-imax*up+dn*imax-c*tfall)
def energy(values,p):
    t=np.abs(values);up=p['tau_us'];dn=p['fall_tau_us']
    a=p['steady_A'];c=p['decay_offset_A']
    imax=a*(-np.expm1(-t/up))
    tfall=dn*np.log1p(imax/c)
    e=a*a*(t-2*up*(1-np.exp(-t/up))+.5*up*(1-np.exp(-2*t/up)))
    e+=dn*(.5*imax**2-imax*c)+c**2*tfall
    return e*1e-6 # A² s
def study():
    L,duo=matrix(48)
    chk=matrix(24)[1]
    err=np.max(abs(duo-chk)/np.diag(duo))
    assert err<.005,err
    out=dict(plate_order=['T+','T-','A+','A-'],plate_uH=(L*1e6).tolist(),pair_uH=(duo*1e6).tolist(),
        quadrature_relative_delta=err,coupling=duo[0,1]/np.sqrt(duo[0,0]*duo[1,1]),lead_assumed_uH=.65)
    for i,axis in enumerate('TA'):
        inductance=duo[i,i]*1e6+.65
        p=params(axis,inductance)
        p['rise_95_us']=p['tau_us']*np.log(20)
        p['end_after_full_pulse_us']=p['fall_tau_us']*np.log1p(p['steady_A']/p['decay_offset_A'])
        p['response']={str(t):float(area(t,p)/p['steady_A']) for t in (50,125,158,400,900,1400,2180)}
        p['max_single_energy_mJ']=energy(2180,p)*p['ballast_ohm']*1000
        p['average_10Hz_W']=energy(2180,p)*p['ballast_ohm']*10
        p['plate_avg_10Hz_W']=energy(2180,p)*p['plate_ohm']*10
        assert p['end_after_full_pulse_us']<210-90
        obs=grid(8,8,7)
        field=pair(axis,obs,traces=entire(axis))[:,0]*p['steady_A']
        coef=np.linalg.lstsq(np.c_[obs,np.ones(len(obs))],field,rcond=None)[0]
        g=coef[1+i]
        p['mTm_xyz']=(coef[:3]*1e6).tolist()
        p['offset_mm']=coef[3]/g
        p['linearity_rms_mm']=np.std(obs@coef[:3]+coef[3]-field)/abs(g)
        p['linearity_worst_mm']=np.max(abs(obs@coef[:3]+coef[3]-field))/abs(g)
        p['weak_A']=params(axis,inductance,4.65,.030,45,.045,.30)['steady_A']
        p['strong_A']=params(axis,inductance,5.25,.042,15,-.035,.10)['steady_A']
        out[axis]=p
    (OUT/'gradient-pulses.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__':study()
