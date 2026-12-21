"""Blinded input to the host axial comparison. All data are synthetic.

The test compares a mechanically translated water tube against the same
three acquisitions without motion. The error bars in this study model
independent thermal noise. Ambient pickup, shifts on reseating, gradient
mispolarity, deformation, and temperature drift are outside this model.
"""
from echo import Laboratory,Grid,simulate,reconstruct,asdict,np,json,out
from check_depth import compare

class Shift:
    def __init__(self,lab,z):
        self.lab=lab
        self.centres=lab.centres
        self.z=z
    def evaluate(self,q,rough):
        return self.lab.evaluate(q+[0.,0.,self.z],rough)
def run():
    lab=Laboratory(z_extent=24)
    g=Grid(angles=1,radial=1,axial=7,fovz=48.)
    rng=np.random.default_rng(20261221)
    n=600
    args=dict(tau=1550,pairs=10,tr=1.2,width=41,span=160)
    stats=dict(origin="Synthetic axial translation. No measurements.",grid=asdict(g),settings=args,seed=20261221,trials=n,
               minutes=3*g.axial*args['tr']*args['pairs']*2/60,axis_mm=((np.arange(g.axial)-g.axial//2)*g.fovz/g.axial).tolist())
    for name in ('tube','water'):
        for rough in (False,True):
            key=name+('_median'if rough else '_nominal')
            data=[]
            for dz in (-5.,5.):
                clean,_,meta=simulate(Shift(lab,dz),name,g,rough=rough,pitch=.345,**args)
                data.append(clean)
            delta=np.array([data[i]for i in [0,1,0]])
            sigma=meta['sigma_mV_one_axis']
            sem=np.full(delta.shape,sigma*2**.5)
            study=compare(g,args['tau'],delta,sem)
            study['z_positions_mm']=[-5,5,-5]
            study['profiles']=[reconstruct(c,g,args['tau'],window=.73).real.ravel().tolist()for c in data]
            for label,move,sd in [('motion',True,1),('null',False,1),('double_noise',True,2)]:
                scores=[];flagged=0
                for j in range(n):
                    shape=(args['pairs'],*delta.shape)
                    err=sd*sigma*(args['pairs']**.5)*(rng.normal(size=shape)+1j*rng.normal(size=shape))
                    y=(delta if move else delta[0])+err.mean(0)
                    d=compare(g,args['tau'],y,np.std(err,axis=0,ddof=1)/np.sqrt(args['pairs']))
                    flagged+=int(bool(d['warnings']))
                    scores.append(d['response_mm'])
                study[label]=dict(response_mm_p05_p50_p95=np.percentile(scores,[5,50,95]).tolist(),unflagged=n-flagged)
            stats[key]=study
            print(key,round(study['response_mm'],2),study['motion'],study['null']['unflagged'],study['double_noise']['unflagged'],flush=True)
    (out/'depth-study.json').write_text(json.dumps(stats,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':run()
