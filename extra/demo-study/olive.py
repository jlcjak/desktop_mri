"""Pit contrast sensitivity with a fixed exterior, using the linearity of the voxel sum."""
from study import *
from controls import ratio
def run(l):
    def plain(name,pitch):
        t=np.arange(-32,33)*pitch
        x,y,z=np.meshgrid(t,t,t,indexing='ij')
        a=density(x,y,z,'olive')>0
        return np.stack((x[a],y[a],z[a]),axis=1),np.full(a.sum(),.74*pitch**3/1000.),np.full(a.sum(),.8),np.full(a.sum(),.055)
    echo.specimen=plain
    k,k1,m=echo.simulate(l,'olive',g,tau,6,.75,41,170,True,.26,626)
    solid=k
    d=np.load(D/'olive-overnight.npz')
    hollow=d['pack']
    iv=Inverse(g,tau)
    rng=np.random.default_rng(35862)
    noise=m['sigma_mV_one_axis']*(rng.standard_normal((60,*g.shape))+1j*rng.standard_normal((60,*g.shape)))
    log=[]
    for f in [.16,.35,.55,.75,1.]:
        s=solid+(hollow-solid)*(1-f)/.84
        v=[ratio(iv.solve(s+n)[13:16].mean(axis=0)) for n in noise]
        r=dict(relative_pit_signal=f,med=float(np.median(v)),dark=int(sum(np.array(v)<.5)),total=len(v))
        print(r)
        log.append(r)
    (D/'pit.json').write_text(json.dumps(log,indent=2)+'\n')
if __name__=='__main__':run(echo.Laboratory())
