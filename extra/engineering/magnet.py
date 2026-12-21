"""Finite cube model. Dimensions in mm, polarization in T. +X main field, +Z bore.
Exact cuboid solution for nominal magnets. Fast dipoles for tolerance deltas.
"""
import numpy as np
from scipy.spatial.transform import Rotation
import magpylib as mag
GAMMA = 42.577478e6
BR=1.24
RINGS=[(48.04,-41.8),(54.45,-12.8),(54.45,12.8),(48.04,41.8)]
def geometry():
    a=np.arange(16)*np.pi/8
    pos=np.vstack([np.column_stack([r*np.cos(a),r*np.sin(a),z+0*a]) for r,z in RINGS])
    axes=np.tile(2*a,4)
    pol=np.column_stack([np.cos(axes),np.sin(axes),0*axes])*BR
    return pos,axes,pol
def cubes(obs):
    pos,angles,_=geometry()
    def chunk(q):
        n=len(q)
        d=mag.func.cuboid_field('B',observers=np.tile(q,(len(pos),1)),dimensions=(10,10,10),polarizations=(BR,0,0),positions=np.repeat(pos,n,axis=0),orientations=Rotation.from_euler('z',np.repeat(angles,n)[:,None]))
        return d.reshape(-1,n,3).sum(0)
    return np.vstack([chunk(obs[k:k+2500]) for k in range(0,len(obs),2500)])
def dipoles(pos,pol,obs):
    m=pol*1000/(4*np.pi)
    x=obs[:,None,:]-pos
    d=(x*x).sum(2)
    return np.sum(3*(x*m).sum(2)[:,:,None]*x/(d**2.5)[:,:,None]-m/(d**1.5)[:,:,None],axis=1)
def probes(radius,half):
    return np.array([[r*np.cos(a),r*np.sin(a),z] for z in np.linspace(-half,half,7) for r in [0,radius/2,radius] for a in np.arange(16)*np.pi/8 if r>0 or a==0])
def perturbations(count=300,seed=4450,sigmas=(.01,1,.15,.13,.15)):
    """Assumed SDs. These are engineering scenarios, not measurements."""
    strength,angle,location,zheight,twist=sigmas
    p,a,m=geometry()
    rng=np.random.default_rng(seed)
    for _ in range(count):
        shifts=np.repeat(rng.normal(0,zheight,4),16)
        rot=Rotation.from_rotvec(np.column_stack([0*a,0*a,np.repeat(rng.normal(0,np.deg2rad(twist),4),16)]))
        q=rot.apply(p)+rng.normal(0,location,p.shape)
        q[:,2]+=shifts
        dirs=rot.apply(Rotation.from_rotvec(rng.normal(0,np.deg2rad(angle),p.shape)).apply(m))
        dirs*=rng.normal(1,strength,(len(p),1))
        yield q,dirs
def series(obs,count=300,**kwargs):
    p,_,m=geometry()
    ideal=cubes(obs); bias=ideal-dipoles(p,m,obs)
    yield np.linalg.norm(ideal,axis=1)*GAMMA
    for q,dirs in perturbations(count=count,**kwargs):
        yield np.linalg.norm(bias+dipoles(q,dirs,obs),axis=1)*GAMMA
def sample():
    p,ang,pol=geometry()
    print('Cube count',len(p),' B(T)',cubes(np.zeros((1,3)))[0], 'Larmor MHz',cubes(np.zeros((1,3)))[0,0]*GAMMA/1e6)
    for r,h in [(5,5),(8,8),(10,10),(11,12)]:
        pts=probes(r,h);values=np.array(list(series(pts)))
        bw=np.ptp(values,axis=1)
        print('diameter, length',r*2,h*2,'mm, ideal spread Hz',round(bw[0]),'MC 10/50/90/95% spans Hz',np.round(np.percentile(bw[1:],[10,50,90,95])))
        grad=np.linalg.lstsq(pts, (values[1:]-values[1:].mean(axis=1,keepdims=True)).T,rcond=None)[0]
        print('p90 of absolute background slopes mT/m',np.round(np.percentile(abs(grad)*1e6/GAMMA,90,axis=1),3))
    # independent polarity test
    for j in [0,4,16,20,23]:
        flip=pol.copy();flip[j]*=-1
        print('one reversed, delta field span Hz',j,np.ptp((dipoles(p,flip,pts)-dipoles(p,pol,pts))[:,0])*GAMMA)
if __name__=='__main__':sample()
