"""Monte Carlo stability of the host reconstruction at several receiver noise levels.
One fixed median-spread field realization each run. Noise multiplier describes
input noise, not the strength of the cubes. No measured probability of success.
"""
from echo import Grid,reconstruct,out
import csv,json
import numpy as np
def compare():
    rng=np.random.default_rng(11623)
    records=[]
    for path in sorted((out/'virtual').glob('*.npz')):
        pack=np.load(path)
        g=Grid(**json.loads(str(pack['geometry'])))
        meta=json.loads(str(pack['info']))
        base=pack['pack']
        tau=int(pack['tau'])
        ref=pack['recon_linear'].real
        ref=ref-ref.mean()
        ref=ref/np.linalg.norm(ref)
        sdev=meta['sigma_mV_one_axis']
        for multiplier in [1.,2.,4.]:
            quality=[]
            weak=[]
            for _ in range(160):
                x=base+multiplier*sdev*(rng.standard_normal(base.shape)+1j*rng.standard_normal(base.shape))
                reference=x[:,g.axial//2,g.radial//2]
                weak.append(np.sum(abs(reference)<4*sdev*multiplier))
                y=reconstruct(x,g,tau,window=.73).real
                y-=y.mean()
                quality.append(np.sum(y*ref)/np.linalg.norm(y))
            p=np.percentile(quality,[10,50,90])
            records.append(dict(name=path.stem,noise_x=multiplier,min_minutes=round(meta['min_minutes'],2),
                central_model_snr=round(meta['central_SNR_median']/multiplier,3),trials=len(quality),
                n_with_any_reference_under_four_sigma=int(sum(t>0 for t in weak)),
                corr_p10=round(p[0],3),corr_p50=round(p[1],3),corr_p90=round(p[2],3)))
            print(path.stem,multiplier,np.round(p,3),records[-1]['n_with_any_reference_under_four_sigma'],flush=True)
    with (out/'receiver-noise.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
if __name__=='__main__':compare()
