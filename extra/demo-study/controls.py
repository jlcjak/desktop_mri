"""Paired simulated noise draws. Ratio test is an illustrative, pre-defined criterion."""
from study import *
def read(name,plan):
    z=np.load(D/(name+'-'+plan+'.npz'))
    m=json.loads(str(z['meta']))
    return z['pack'],m['sigma_mV_one_axis'],Grid(**m['g'])
def ratio(a):
    t=(np.arange(25)-12)*.8
    rr=np.hypot(t,t[:,None])
    return a[rr<=1.55].mean()/a[(rr>4.0)&(rr<=5.2)].mean()
def quick(k,grid):return reconstruct(k,grid,tau,n=25,window=.73).real[0]
if __name__=='__main__':
    iv=Inverse(g,tau)
    results=[]
    for plan in ['quick','overnight']:
        for name in names:
            s,sigma,grid=read(name,plan)
            rng=np.random.default_rng(35862)
            trials=120 if name in ['raspberry','solid'] or plan=='quick' else 40
            n=sigma*(rng.standard_normal((trials,*grid.shape))+1j*rng.standard_normal((trials,*grid.shape)))
            for level in [1,2]:
                v=[]
                for noise in n:
                    k=s+level*noise
                    a=quick(k,grid) if plan=='quick' else iv.solve(k)[13:16].mean(axis=0)
                    v.append(ratio(a))
                result=dict(plan=plan,name=name,noise=level,count=len(v),dark=int(np.sum(np.array(v)<.5)),p05_med_p95=np.round(np.percentile(v,[5,50,95]),3).tolist())
                print(result,flush=True)
                results.append(result)
    (D/'controls.json').write_text(json.dumps(results,indent=2)+'\n')
