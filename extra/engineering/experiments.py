"""Reproducible virtual experiments at modest resolution.
These are forward simulations using thermal noise assumptions. File metadata
retains every setting. Timing is a lower bound before indexing and transfers.
"""
from echo import *
from presets import PRESETS
def batches():
    return [(name,p.sample,p.grid,p.tau,p.pairs,p.tr,p.span)for name,p in PRESETS.items()]

def scan():
    lab=Laboratory()
    errors=lab.verify()
    print('Interpolation test over 500 candidates',errors,flush=True)
    stats=dict(variations=lab.variation,frequency_Hz=lab.centres.tolist(),interpolation=errors,cases={})
    extended=Laboratory(z_extent=20)
    stats['long_tube_interpolation']=extended.verify()
    d=out/'virtual';d.mkdir(exist_ok=True,parents=True)
    for title,name,g,tau,pairs,tr,span in batches():
        simulated=extended if name=="tube" else lab
        t0=time.monotonic()
        ramp=PRESETS[title].window
        reference,q=ideal_projection(g,name,tau,n=99)
        a,b,meta_i=simulate(simulated,name,g,tau,pairs,tr,41,span,False,pitch=.345)
        c0,c,meta=simulate(simulated,name,g,tau,pairs,tr,41,span,True,pitch=.345)
        # One-dimensional presentations and transverse or volume cases use
        # exactly the signed coordinates, weights and phase reference of the host.
        obs=dict(linear=reference,nominal=a,pack=c0,sampled=c)
        vol={k:reconstruct(x,g,tau,window=ramp) for k,x in obs.items()}
        corr=lambda x,y:float(np.corrcoef(x.real.ravel(),y.real.ravel())[0,1])
        metrics={k:corr(vol["linear"],x) for k,x in vol.items()}
        stats['cases'][title]=dict(nominal=meta_i,median_pack=meta,correlation_to_linear=metrics)
        np.savez_compressed(d/(title+'.npz'),**obs,k=c,**{'recon_'+k:x for k,x in vol.items()},
            geometry=json.dumps(asdict(g)),info=json.dumps(meta),tau=tau,
            window=ramp,origin='Synthetic phase-cycled echo with assumed inhomogeneity and thermal noise')
        print(title,'minutes',round(meta['min_minutes'],2),'SNR median',round(meta['central_SNR_median'],3),
              'corr',[round(x,3)for x in metrics.values()],'sec',round(time.monotonic()-t0,2),flush=True)
        (out/'echo-study.json').write_text(json.dumps(stats,indent=2)+'\n')
if __name__=='__main__':scan()
