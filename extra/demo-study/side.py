"""One fixed view. Longitudinal projection across the whole specimen."""
from study import *
from echo import interpolate_z
grid=Grid(angles=1,radial=13,axial=15,fov=20)
def view(k):
    return interpolate_z(reconstruct(k,grid,tau,n=121,window=.73),145).real[:,0,:]
def score(img):
    x=(np.arange(121)-60)*20/121
    z=(np.arange(145)-72)*24/145
    cut=img[np.abs(z)<1.6]
    c=cut[:,np.abs(x)<1.0].mean()
    s=cut[:,(np.abs(x)>3.2)&(np.abs(x)<4.8)].mean()
    return c/s
if __name__=='__main__':
    echo.specimen=sample
    l=echo.Laboratory()
    log=[]
    for name in ['raspberry','solid','cucumber','olive']:
        k,k1,m=echo.simulate(l,name,grid,tau,6,.75,41,170,True,.26,626)
        np.savez_compressed(D/(name+'-side.npz'),pack=k,sampled=k1,meta=json.dumps(m))
        rng=np.random.default_rng(35862)
        noise=m['sigma_mV_one_axis']*(rng.standard_normal((120,*grid.shape))+1j*rng.standard_normal((120,*grid.shape)))
        for level in (1,2):
            v=np.array([score(view(k+level*z)) for z in noise])
            result=dict(name=name,noise=level,med=float(np.median(v)),dark=int(sum(v<.7)),total=len(v),minutes=m['min_minutes'])
            print(result)
            log.append(result)
    (D/'side.json').write_text(json.dumps(log,indent=2)+'\n')
