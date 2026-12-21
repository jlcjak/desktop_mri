#!/usr/bin/env python3
"""Compare empty and water echoes at two pulse delays. Offline, USB stays closed.

Supply four freshly acquired directories in this order
    empty-short water-short empty-long water-long
Use the bench guide settings. The check compares a 160 us window centred at
the predicted echo against timings expected for a disturbance locked to the
refocusing pulse. A broad, flat echo can legitimately fail the timing screen.
A passing result is evidence to repeat, never an identification of the signal.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from instrument import ECHO, Shot
from verify_capture import frames, reduce_run, pairs

SPAN=160
def contrast(wet,dry):
    """Inputs have shape [pairs, offsets]. The first pair is a warm-up."""
    wet,dry=(np.asarray(a,complex) for a in (wet,dry))
    if wet.shape!=dry.shape or wet.ndim!=2 or len(wet)<8 or wet.shape[1]<2:
        raise ValueError('Use the same number of phase pairs, at least eight, in all four captures')
    if not(np.isfinite(wet).all() and np.isfinite(dry).all()):
        raise ValueError('Invalid complex samples')
    wet,dry=wet[1:],dry[1:]
    def sem(x):return np.std(x,axis=0,ddof=1)/np.sqrt(len(x))
    blank=dry.mean(0)
    net=wet.mean(0)-blank
    sb=sem(dry)
    se=np.hypot(sb,sem(wet))
    # First offset is zero, second is the competing fixed-interval timing.
    c,other=abs(net[:2])
    if min(se[0],se[1],sb[0])<1.e-10:raise ValueError('Cannot estimate noise from identical repeats')
    timing=float((c-other)/np.hypot(se[0],se[1]))
    flags=[]
    if c/se[0]<5:flags.append('Water minus empty is under five combined standard errors')
    if abs(blank[0])>3.5*sb[0] or abs(blank[0])>.30*c:flags.append('The empty tube already has a substantial response')
    if timing<2:flags.append('Timing is unresolved or also fits a disturbance tied to the second pulse')
    a,b=np.array_split(wet-dry,2)
    if min((s[:,0].mean()*net[0].conjugate()).real for s in (a,b))<=0:
        flags.append('The phase did not repeat across both halves')
    return dict(response_counts=float(c),error_counts=float(se[0]),response_over_sem=float(c/se[0]),
                empty_counts=float(abs(blank[0])),empty_over_sem=float(abs(blank[0])/sb[0]),
                alternative_counts=float(other),timing_margin=float(timing),warnings=flags)

def read(folder):
    a,d,origin=reduce_run(folder)
    if origin!='hardware' or a['task']!='echo':
        raise ValueError('Use four original hardware echo directories')
    pairs(a,d)  # checks pair order, matching polarities and completeness
    if a['pairs']<8 or a['pairs']>64:raise ValueError('Use 8 to 64 pairs')
    if not (np.isfinite([a[k] for k in ('tr','span','offset')]).all()
            and .1<=a['tr']<=60 and 5<=a['span']<=200 and abs(a['offset'])<=25):
        raise ValueError('Check repetition time, span and timing offset')
    if max(h[3] for h in d)>.002 or any(not 0<=h[4]<3850 for h in d):
        raise ValueError('Overload or clipping. Stop and investigate.')
    for j,(_,shot,*_) in enumerate(d):
        expected=Shot(ECHO,a['hz'],a['pulse'],a['tau'],phase=2*(j%2),pre=600,post=600)
        if shot!=expected:raise ValueError('Echo settings or wide timing windows disagree')
    meta={k:a[k] for k in ('tr','span','offset','pairs','hz','pulse')}
    return meta,a['tau'],hashlib.sha256((Path(folder)/'traces.u8').read_bytes()).digest()

def extract(folder,offsets):
    """Demodulate fixed-width windows with independent DC fits.
    Apply the linear fit to half-differences to reduce common pickup first.
    """
    t=None
    data=[]
    for _,f in frames(folder):
        if t is None:
            t=f.time_us-f.centre
            carrier=2*np.pi*f.carrier*f.time_us*1.e-6
            basis=np.stack([np.cos(carrier),-np.sin(carrier),np.ones(len(t))],axis=1)
        data.append(f.samples)
    a=np.asarray(data,dtype=float)
    y=.5*(a[::2]-a[1::2])
    q=[]
    for o in offsets:
        lo,hi=np.searchsorted(t,[o-SPAN*.5,o+SPAN*.5])
        if hi-lo!=SPAN*22:raise ValueError('Window exceeds capture bounds')
        fit=np.linalg.pinv(basis[lo:hi])
        q.append(y[:,lo:hi]@(fit[0]+1j*fit[1]))
    return np.array(q).T

def analyze(folders):
    if len({Path(d).resolve() for d in folders})!=4:raise ValueError('Use four separate, fresh recordings')
    runs=[read(s) for s in folders]
    if len({r[2] for r in runs})!=4:raise ValueError('Found reused ADC data')
    settings=runs[0][0]
    if any(s!=settings for s,*_ in runs):raise ValueError('Match every setting except the two delays')
    t0,t1,t2,t3=[r[1] for r in runs]
    dt=t2-t0
    if t0!=t1 or t2!=t3 or not 200<=dt<=480:
        raise ValueError('Use empty then water at each delay, short first. Increase tau by 200 to 480 us.')
    line=np.arange(-490,491,10)
    detail=[]
    for k,t in enumerate([t0,t2]):
        # A pickup at fixed delay after the 180 pulse that coincides with
        # the long echo would sit +dt late here on the short sequence.
        alt=(1-2*k)*dt
        offsets=np.r_[0,alt,line]+settings['offset']
        dry,wet=[extract(f,offsets) for f in folders[k*2:k*2+2]]
        row=contrast(wet,dry)
        row.update(tau_us=t,echo_us=2*t,alternative_offset_us=alt)
        net=wet[1:,2:].mean(0)-dry[1:,2:].mean(0)
        row['difference_counts']=abs(net).tolist()
        row['blank_counts']=abs(dry[1:,2:].mean(0)).tolist()
        detail.append(row)
    return dict(origin='hardware',settings=settings,window_us=SPAN,discarded_pairs_per_run=1,
                offset_axis_us=line.tolist(),runs=detail,
                warnings=[f"{d['tau_us']} us. {w}" for d in detail for w in d['warnings']])

def chart(report,path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,1,figsize=(10,5.6),sharex=True,sharey=True)
    fig.subplots_adjust(left=.10,right=.965,top=.81,bottom=.18,hspace=.22)
    ink='#18313a'
    fig.text(.10,.945,'Water response  /  timing check',size=18,color=ink,weight='bold',va='top')
    fig.text(.10,.87,'Compared at the same time after the second pulse. Each window is 160 µs wide.',color='#4e656a')
    for ax,d in zip(axes,report['runs']):
        tau=d['tau_us']
        t=np.array(report['offset_axis_us'])+tau+report['settings']['offset']
        ax.axvspan(tau-SPAN/2,tau+SPAN/2,color='#dff1ed',zorder=-2)
        ax.axvline(tau,color='#207569',lw=1,ls=':')
        ax.axvline(tau+d['alternative_offset_us'],color='#ad6245',ls='--',lw=1)
        ax.plot(t,d['difference_counts'],color='#087b71',lw=2.1,label='Water minus empty')
        ax.plot(t,d['blank_counts'],color='#7b838c',lw=1.5,label='Empty')
        ax.text(.99,.88,f'TE {2*tau/1000:.2f} ms',color=ink,ha='right',va='top',transform=ax.transAxes)
        ax.spines[['top','right','left']].set_visible(False)
        ax.spines['bottom'].set_color('#c1cece')
        ax.tick_params(length=0,pad=6,colors=ink)
        ax.grid(axis='y',color='#d9e3e3',lw=.6,zorder=-1)
        ax.set_ylim(bottom=0)
        ax.set_ylabel('ADC counts',color=ink)
    axes[1].set_xlabel('Time from the refocusing pulse (µs)',color=ink,labelpad=7)
    axes[0].legend(loc='upper left',frameon=False,fontsize=9)
    fig.text(.10,.035,'Green marks the predicted echo. Dashed lines mark the other test delay. Timing alone cannot establish resonance.',fontsize=9,color='#536a6f')
    with path.open('xb') as f:fig.savefig(f,format='png',dpi=180)
    plt.close(fig)

if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__)
    app.add_argument('folders',type=Path,nargs=4,metavar='CAPTURE')
    app.add_argument('--out',type=Path,help='Save a new JSON record and a PNG next to it')
    args=app.parse_args()
    try:
        r=analyze(args.folders)
        if args.out:
            if args.out.suffix.lower()!='.json':raise ValueError('Use a .json output file')
            plot=args.out.with_suffix('.png')
            if plot.exists():raise FileExistsError(plot)
            with args.out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
            chart(r,plot)
        for d in r['runs']:
            print(f"TE {d['echo_us']} us. Difference {d['response_counts']:.3f} counts, {d['response_over_sem']:.2f} combined standard errors. Timing margin {d['timing_margin']:.2f}.")
        if r['warnings']:
            print('Hold. '+' / '.join(r['warnings']))
            raise SystemExit(1)
        print('Two delayed responses cleared the screen. Repeat the test, then check dependence on position and pulse width.')
    except (OSError,ValueError,TypeError,KeyError) as e:app.error(str(e))

