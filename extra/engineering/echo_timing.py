"""Prediction for two water timings and three pickup cases.

No hardware or measurements. Direct 3-vector propagation in the rotating
frame at each sample location, in order, compared with echo.py's independent
pair summation. The transverse component is spoiled between excitations.
Thermal replicates use independent non-overlapping central / control windows.
Timing margins are heuristic. Real hum, phase-dependent pickup, poor shimming,
temperature, motion and sample replacement can generate other responses.
"""
from echo import (np,out,json,Laboratory,specimen,model_fields,chain,pulse,simulate,Grid)
from check_echo import SPAN,contrast

def propagate(lab,name,rough,tau,pairs,tr,width,offsets,pitch=.345):
    p,v,t1,t2=specimen(name,pitch)
    df,t,b,rf=model_fields(lab,p,0.,rough)
    gain=chain(lab.centres[int(rough)])
    per_ml=gain['adc_mVpeak_ml']
    sigma=gain['adc_rms_mV_50us']*np.sqrt(50/(2*SPAN))
    f1=abs(rf)*.25e6/gain['t90_us']
    phi=np.angle(rf)
    rot=[pulse(f1,df,width,phi+i*np.pi) for i in [0,1]]
    ref=pulse(f1,df,2*width,phi+np.pi/2)
    pre=tau-1.5*width
    post=tau-width
    z=np.ones_like(t1)
    rw=1.-np.exp(-pre*1.e-6/t1)
    delay=np.exp(-pre*1.e-6/t2-2j*np.pi*pre*1.e-6*df)
    restore=np.exp(-(tr-(tau+1.5*width)*1e-6)/t1)
    spin=[]
    for j in range(pairs*2):
        excitation=rot[j%2]
        early=z*(excitation[0][2]+1j*excitation[1][2])*delay
        along=z*excitation[2][2]*(1-rw)+rw
        x,y,m=[row[0]*early.real+row[1]*early.imag+row[2]*along for row in ref]
        spin.append(x+1j*y)
        z=1.+(m-1.)*restore
    spin=.5*(np.asarray(spin[::2])-np.asarray(spin[1::2]))
    f=v*per_ml*np.conj(rf)*np.sinc(df*SPAN*1e-6)
    signal=[]
    for o in offsets:
        trace=f*np.exp(-(post+o)*1.e-6*(1/t2+2j*np.pi*df))
        signal.append(spin@trace)
    q=np.array(signal).T
    target,_,_=simulate(lab,name,Grid(angles=1,radial=1,axial=1),tau,pairs,tr,width,SPAN,rough,pitch=pitch)
    diff=float(abs(q[:,0].mean()-target.item()))
    assert diff<1.e-8,diff
    return q,float(sigma),diff

def run():
    lab=Laboratory(z_extent=20)
    rng=np.random.default_rng(34993)
    opts=dict(pairs=12,tr=1.2,width=41)
    n=600
    axis=np.arange(-490,491,10)
    times=[1550,1900]
    study=dict(origin='Simulated only. No ADC recordings.',conditions=opts,taus_us=times,
        span_us=SPAN,seed=34993,independent_trials_per_case=n,offsets_us=axis.tolist(),models={})
    for name in ['tube','water']:
        for rough in [False,True]:
            d=[]
            for j,tau in enumerate(times):
                alt=times[1-j]-tau
                q,sigma,err=propagate(lab,name,rough,tau,offsets=np.r_[0,alt,axis],**opts)
                d.append(dict(centre_mean_mV=float(abs(q[1:,0].mean())),control_mean_mV=float(abs(q[1:,1].mean())),
                       single_pair_quadrature_sigma_mV=sigma,reference_difference_mV=err,
                       trace_mV=abs(q[1:,2:].mean(0)).tolist(),data=q[:,:2]))
            active=np.array([row.pop('data')for row in d])
            results={}
            still=np.array([active[0],active[0,:,::-1]])
            flat=np.repeat(active[:,:,:1],2,axis=2)
            tests={'sample':(active,0,1),'double_noise':(active,0,2),'empty':(0,0,1),
                   'persistent_carrier':(flat,0,1),'delayed_transient':(still,0,1),
                   'matching_blank':(active,active,1)}
            for key,(a,b,scale) in tests.items():
                ok=0
                low_signal=0
                no_timing=0
                for _ in range(n):
                    noise=sigma*scale*(rng.standard_normal((2,*active.shape))+1j*rng.standard_normal((2,*active.shape)))
                    stats=[contrast(x,y) for x,y in zip(a+noise[0],b+noise[1])]
                    ok+=int(not any(r['warnings'] for r in stats))
                    low_signal+=int(min(r['response_over_sem'] for r in stats)<5)
                    no_timing+=int(min(r['timing_margin'] for r in stats)<2)
                results[key]=dict(cleared_both_screens=ok,any_low_contrast=low_signal,any_ambiguous_time=no_timing)
            label=name+('_median'if rough else '_nominal')
            study['models'][label]=dict(trace=d,trials=results)
            print(label,[[round(row[k],3) for k in ('centre_mean_mV','control_mean_mV','single_pair_quadrature_sigma_mV')]for row in d],{key:v['cleared_both_screens'] for key,v in results.items()},flush=True)
    (out/'echo-timing.json').write_text(json.dumps(study,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':run()
