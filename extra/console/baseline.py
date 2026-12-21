"""Look for near-carrier interference in archived, RF-disabled traces.

Read-only. Use two equal settings with and without the external 5 V adapter.
A 300 us noise record resolves only a few kHz. A narrow or broad peak may
be pickup, clock leakage, amplifier instability, or simple noise variation.
"""
from pathlib import Path
import numpy as np
import csv,json,argparse
from verify_capture import frames
from instrument import NOISE,ADC_HZ
def inspect(folder):
    folder=Path(folder)
    args=json.loads((folder/'run.json').read_text())['args']
    if args['task']!='noise':raise ValueError('Use RF-off noise captures')
    power=[];iq=[];bias=[];headroom=[]
    span=args['span'];offset=args['offset']
    for row,f in frames(folder):
        if f.shot.mode!=NOISE or f.shot.hz!=args['hz']:raise ValueError('Inconsistent RF-off settings')
        x=f.samples.astype(float)
        bias.append(x.mean());headroom.append(min(x.min(),255-x.max()))
        x-=x.mean()
        win=np.hanning(x.size)
        power.append(np.abs(np.fft.rfft(x*win)*2/win.sum())**2)
        iq.append(f.demod(span,offset))
    if len(iq)!=2*args['pairs'] or len(iq)<8:raise ValueError('Collect at least four pairs of noise traces')
    amp=np.sqrt(np.mean(power,axis=0))
    hz=np.fft.rfftfreq(len(x),1/ADC_HZ)
    roi=np.where(abs(hz-args['hz'])<56000)[0]
    high=roi[np.argmax(amp[roi])]
    typical=np.median(amp[roi])
    prominence=20*np.log10(max(1,amp[high]/max(typical,1e-12)))
    warnings=[]
    if prominence>8:warnings.append('Pronounced narrow peak in the receive band')
    if min(headroom)<3:warnings.append('Little ADC headroom')
    if abs(np.mean(bias)-128)>35:warnings.append('Check receiver bias')
    iq=np.array(iq)
    result=dict(traces=len(power),settings=dict(hz=args['hz'],span_us=span,offset_us=offset,n_samples=len(x)),
                bin_Hz=hz[1],bias_counts=float(np.mean(bias)),headroom_counts=int(min(headroom)),
                carrier_rms_counts=float(np.sqrt(np.mean(abs(iq)**2))),
                peak_bin_Hz=float(hz[high]),peak_above_local_median_db=float(prominence),
                peak_rms_of_sinusoid_amplitude_counts=float(amp[high]),warnings=warnings)
    return result,hz,amp
def compare(base,connected=None,spectrum=None):
    a,f,r=inspect(base)
    out={'A':a}
    cols={'frequency_Hz':f,'A_counts':r}
    if connected:
        b,g,q=inspect(connected)
        if b['settings']!=a['settings'] or not np.array_equal(f,g):raise ValueError('Compare the same settings')
        out['B']=b;cols['B_counts']=q
        x=a['carrier_rms_counts'];y=b['carrier_rms_counts']
        if min(x,y)<=1e-12:raise ValueError('Zero RMS. Inspect receiver.')
        out['B_minus_A_dB']=20*np.log10(y/x)
        if out['B_minus_A_dB']>3:
            out['caution']='Over 3 dB increase. Repeat and check supply, cable positioning and interference.'
    if spectrum:
        with Path(spectrum).open('x',newline='')as f:
            w=csv.writer(f);w.writerow(cols.keys())
            w.writerows(zip(*cols.values()))
    return out
if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__)
    app.add_argument('base',type=Path)
    app.add_argument('connected',type=Path,nargs='?')
    app.add_argument('--spectrum',type=Path)
    args=app.parse_args()
    try:print(json.dumps(compare(**vars(args)),indent=2,allow_nan=False))
    except (OSError,ValueError,KeyError)as e:app.error(str(e))
