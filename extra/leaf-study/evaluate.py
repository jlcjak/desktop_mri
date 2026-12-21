"""Offline noise reruns for a synthetic leaf. Synthetic truth is used only for scoring."""
from refine import Inverse,Grid,Path,np,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engineering'))
from echo import reconstruct,interpolate_z,phantom
from scipy.ndimage import gaussian_filter
def baseline(k,g,tau,blur=.55):
 # evaluate previous reconstruction directly at the same sample spacing
 n=75
 v=interpolate_z(reconstruct(k,g,tau,n=n,window=.73),87).real
 return gaussian_filter(v,(blur*87/g.fovz,blur*n/g.fov,blur*n/g.fov),mode='wrap')[1::3,1::3,1::3]
def truth(iv,name='leaf'):
 z,y,x=np.ogrid[-43:44,-37:38,-37:38]
 v=phantom(x*iv.g.fov/75,y*iv.g.fov/75,z*iv.g.fovz/87,name)[0]
 return gaussian_filter(v,(.55*87/iv.g.fovz,.55*75/iv.g.fov,.55*75/iv.g.fov),mode='constant')[1::3,1::3,1::3]
def err(a,t):
 a=a.clip(min=0)
 return np.linalg.norm(t-a*np.sum(t*a)/(a*a).sum())/np.linalg.norm(t)
if __name__=='__main__':
    loc=Path(__file__).parent
    d=np.load(loc/'night.npz')
    m=json.loads(str(d['meta']));g=Grid(**m['g']);tau=m['tau']
    iv=Inverse(g,tau)
    rng=np.random.default_rng(763402)
    A=rng.normal(size=(29,25,25)).astype('f')
    B=(rng.normal(size=(15,208))+1j*rng.normal(size=(15,208))).astype('F')
    assert np.isclose(np.vdot(iv.A(A),B).real,np.vdot(A,iv.adj(B)),rtol=1.e-4)
    t=truth(iv)
    a=iv.solve(d['sampled'])
    assert np.allclose(a,np.load(loc/'refined.npz')['volume'])
    coil=np.load(loc/'test18.npz')
    scale=json.loads(str(coil['meta']))['sigma_mV_one_axis']/m['sigma_mV_one_axis']
    res=[]
    for i in range(120):
        k=d['pack']+m['sigma_mV_one_axis']*(rng.normal(size=g.shape)+1j*rng.normal(size=g.shape))
        prev=baseline(k,g,tau)
        smooth=baseline(k,g,tau,.85)
        nxt=iv.solve(k)
        assert np.isfinite(nxt).all() and nxt.min()>=0
        alt=iv.solve(coil['pack']+scale*(k-d['pack']))
        res.append([err(a,t) for a in [prev,smooth,nxt,alt]])
    x,y,z,u=np.array(res).T
    print('18 turns',u.mean(),1-u.mean()/x.mean(),sum(u<z))
    print('mean error',x.mean(),y.mean(),z.mean(),'relative gain',1-z.mean()/x.mean(),'better',sum(z<x),sum(z<y))
    np.savetxt(loc/'noise-tests.csv',res,delimiter=',',header='prior,smoother_prior,refined,refined_18turns',comments='')
