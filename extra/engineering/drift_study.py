"""Inter-view drift diagnostic under explicit, simulated conditions.
Independent test of drift.Tracker using finite-duration pulse response over
a median-spread field map. This predicts centre-echo visibility, not images.
"""
from echo import Laboratory,specimen,model_fields,chain,pulse,reduced,np,out,json
from presets import PRESETS
from drift import Tracker,SPAN,GAP
from pathlib import Path
import math
rng=np.random.default_rng(550723)
offsets=np.arange(-10000,10001,125)
def lookup(lab,name):
    preset=PRESETS[name]
    q=json.loads((out/'echo-study.json').read_text())['cases'][name]['median_pack']
    width=41
    p,w,T1,T2=specimen(preset.sample,.59)
    rfchain=chain(lab.centres[1])
    tau=preset.tau
    f=rfchain['t90_us']
    pre=tau-1.5*width
    post=tau-width
    grid=preset.grid
    # Hold longitudinal weight at a representative recovered value. Omit
    # unwanted coherence paths. Match the median reference magnitude of the
    # complete phase-cycled experiment at the original carrier.
    recovery=(1-np.exp(-preset.tr/T1))*np.exp(-(2*tau)*1e-6/T2)
    result=[]
    for stop in grid.encode(tau)[2]:
        angle=grid.direction*2*np.pi*stop/grid.steps
        d,_,_,rf=model_fields(lab,p,angle,True)
        f1=abs(rf)*.25e6/f
        phase=np.angle(rf)
        def spec(d):
            first=pulse(f1,d,width,phase)
            second=pulse(f1,d,2*width,phase+np.pi/2)
            v=(first[0][2]+1j*first[1][2])*np.exp(-2j*np.pi*d*pre*1e-6)
            # Only the refocused pathway for this drift test. Use the actual
            # positive-frequency voltage convention of Frame.demod.
            m=np.conj(w*recovery*rf.conj()*reduced(second)[1]*np.conj(v)*np.exp(-2j*np.pi*d*post*1e-6))
            early=np.exp(-1j*np.pi*d*GAP*1e-6)
            ref=m*np.sinc(SPAN*d*1e-6)
            return np.array([np.sum(ref*early),np.sum(ref*early.conj()),np.sum(m*np.sinc(preset.span*d*1e-6))])
        result.append([spec(d+off)for off in offsets])
    data=np.array(result)
    coeff=q['central_SNR_median']/np.median(abs(data[:,len(offsets)//2,2]))
    # Normalize by full-window one-axis noise to avoid dependence on ADC scale.
    return data*coeff
def value(table,view,detune):
    assert offsets[0]<=detune<=offsets[-1],detune
    t=(detune-offsets[0])/(offsets[1]-offsets[0])
    i=min(int(t),len(offsets)-2)
    return (1-(t-i))*table[view,i]+(t-i)*table[view,i+1]
def simulate(name,table,thermal,noise,trials):
    p=PRESETS[name]
    base=1536509
    times=np.arange(p.grid.angles)/(p.grid.angles-1)
    freq=times*thermal*-2166.
    # Convert full-window SEM to noise of each independent, half-window pair.
    sigma=np.sqrt(p.pairs*p.span/SPAN)*noise
    final0=float(abs(value(table,-1,freq[-1])[2]))
    final1=[];bad=0;asleep=0;residual=[];history=[]
    for i in range(trials):
        monitor=Tracker(base,True)
        for j,hz in enumerate(freq):
            delta=hz-(monitor.hz-base)
            y=value(table,j,delta)
            shape=(p.pairs,2,2)
            z=y[None,None,:2]*np.array([1.,-1])[None,:,None]+np.sqrt(2)*sigma*(rng.normal(size=shape)+1j*rng.normal(size=shape))
            v=monitor.record(j,z,last=j==len(freq)-1)
            if monitor.warning:break
            if v['quality']!='ok':asleep+=1
        if monitor.warning:bad+=1
        else:
            final1.append(abs(y[2]))
            residual.append(abs(delta))
            history.append(monitor.hz-base)
    def pct(q):return [round(float(z),2)for z in np.percentile(q,[10,50,90])]if len(q)else []
    return dict(preset=name,temperature_ramp_K=thermal,noise_multiplier=noise,attempts=trials,
        stops=bad,last_view_dropouts=int(sum(abs(v)<4.*noise for v in final1)),
        last_reference_SNR_without_tracking=round(final0/noise,2),
        last_reference_SNR_with_tracking=pct(np.asarray(final1)/noise),
        absolute_residual_Hz=pct(residual),carrier_change_Hz=pct(history),untrusted_references=asleep)
def main():
    report=dict(method='Median-spread magnet realization, actual B1, finite 41/82 us pulses, refocused echo pathway, linear common thermal drift sampled at view starts, ideal further stability within each view. No common-mode pickup. Calibrate at the first view. Independent Gaussian I/Q window noise. Results for survivors are 10/50/90th percentiles. Limits and failure counts matter as much as the survivors. This cannot validate thermal stability or identify MR.',cases=[])
    lab=Laboratory()
    for name in ('control','volume'):
        table=lookup(lab,name)
        for noise in [1.,2.]:
            for thermal in [0.,1.,2.]:
                rec=simulate(name,table,thermal,noise,160)
                report['cases'].append(rec)
                print(name,noise,thermal,rec['stops'],rec['last_reference_SNR_without_tracking'],rec['last_reference_SNR_with_tracking'],rec['absolute_residual_Hz'],flush=True)
    (out/'drift.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()

