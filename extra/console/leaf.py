#!/usr/bin/env python3
"""Control the prototype, save raw traces, and reconstruct small Fourier data sets."""
from __future__ import annotations
from dataclasses import replace,asdict
from pathlib import Path
import argparse, csv, json, math, sys, time, zlib
import numpy as np
from imaging import Grid,reconstruct,save_view
from instrument import Device,Shot,Frame,InstrumentError,ports,NOISE,TUNE,ECHO,FID,spatial_iq,SPATIAL_PHASE
from presets import PRESETS
from drift import Tracker,quadratures,MIN_PAIRS

def parse(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--port',help='USB CDC device, for example /dev/ttyACM0')
    cli.add_argument('--covered',action='store_true',help='Operator confirms inanimate sample, restrained magnet, clear mechanism and insulating cover installed')
    cmd=cli.add_subparsers(dest='task',required=True)
    cmd.add_parser('ports')
    cmd.add_parser('status')
    cmd.add_parser('presets',help='show the experiments and minimum acquisition times')
    prev=cmd.add_parser('preview',help='reconstruct an included synthetic example, fully offline')
    prev.add_argument('preset',choices=PRESETS,nargs='?',default='profile')
    prev.add_argument('--window',type=float)
    prev.add_argument('--model',choices=['linear','nominal','pack','sampled'],default='sampled')
    prev.add_argument('--out',type=Path,default=Path(time.strftime('synthetic-%Y%m%d-%H%M%S')))
    mv=cmd.add_parser('index');mv.add_argument('steps',type=int);mv.add_argument('--period',type=int,default=2700)
    turn=cmd.add_parser('tour',help='mechanical demo only, 16 stops, no RF')
    turn.add_argument('--steps',type=float,default=4075.77,help='measured half steps per turn')
    turn.add_argument('--period',type=int,default=2350)
    turn.add_argument('--takeup',type=int,default=256)
    for name in ['noise','tune','fid','echo','sweep','nutation','plan','scan']:
        q=cmd.add_parser(name)
        q.add_argument('--hz',type=int,default=1536509)
        q.add_argument('--pulse',type=int,default=41,help='90 degree burst width in us')
        q.add_argument('--tau',type=int,default=1900,help='half echo time, us')
        q.add_argument('--tr',type=float,default=.6,help='minimum shot interval in seconds')
        q.add_argument('--pairs',type=int,default=2)
        q.add_argument('--span',type=float,default=50.,help='coherent echo averaging window, us')
        q.add_argument('--offset',type=float,default=0.,help='measured centre correction, us')
        q.add_argument('--out',type=Path,default=Path(time.strftime('capture-%Y%m%d-%H%M%S')))
        if name in ('tune','sweep','nutation'):
            q.add_argument('--start',type=int,default=1200000 if name=='tune' else 1480000 if name=='sweep' else 10)
            q.add_argument('--end',type=int,default=1900000 if name=='tune' else 1600000 if name=='sweep' else 85)
            q.add_argument('--step',type=int,default=10000 if name=='tune' else 4000 if name=='sweep' else 5)
        if name in ('plan','scan'):
            q.add_argument('--preset',choices=PRESETS,help='use a named experiment, then override any individual setting')
            q.add_argument('--track',action='store_true',help='optional bounded frequency updates between views, after a confirmed echo')
            q.add_argument('--window',type=float,default=.35,help='Hann taper fraction in [0,1]')
            q.add_argument('--takeup',type=int,default=256,help='initial forward motion before setting the angular origin')
            q.add_argument('--period',type=int,default=2700,help='index period in microseconds')
            for key,default in asdict(Grid()).items():
                q.add_argument('--'+key.replace('_','-'),type=type(default),default=default)
    q=cmd.add_parser('reconstruct')
    q.add_argument('input',type=Path);q.add_argument('--window',type=float)
    q.add_argument('--out',type=Path,default=None)
    argv=sys.argv[1:] if argv is None else list(argv)
    parsed=cli.parse_args(argv)
    if parsed.task in ('plan','scan') and parsed.preset:
        # Parse twice so explicit arguments win, including --key=value.
        cmd.choices[parsed.task].set_defaults(**PRESETS[parsed.preset].settings())
        parsed=cli.parse_args(argv)
    if getattr(parsed,'window',None) is not None and not 0<=parsed.window<=1:
        cli.error('Choose a window from 0 to 1')
    return parsed

def get_grid(a):
    check_motion(a)
    g=Grid(**{k:getattr(a,k) for k in asdict(Grid())})
    g.encode(a.tau)
    if g.angles>1 and g.radial==1:raise ValueError('Select one angle for a purely axial profile')
    if a.track and (a.pairs<MIN_PAIRS or g.angles<2 or abs(a.offset)>25):
        raise ValueError('Tracking needs at least four pairs, multiple angles and an offset within 25 us.')
    return g

def check_motion(a):
    if not (0<=a.takeup<=512 and 1800<=a.period<=8000 and 3500<=a.steps<=4600):
        raise ValueError('Check takeup (0 to 512), period (1800 to 8000 us), and measured half steps per turn.')

def take_up(dev,a):
    if a.takeup:
        dev.move(a.takeup,a.period)
        time.sleep(.25)

def tour(dev,a):
    check_motion(a)
    take_up(dev,a)
    print('Mechanical run only. First stop defines the origin. No RF.')
    start=time.monotonic()
    last=0
    for stop in range(1,17):
        dest=round(stop*a.steps/16)
        dev.move(dest-last,a.period)
        last=dest
        # Always allow the shaft to settle even when the link is slow.
        time.sleep(max(.25,start+stop*15./16-time.monotonic()))
    dev.off()
    print(f'{last} commanded half steps after take-up in {time.monotonic()-start:.2f} s.')

def describe(a,g):
    t,z,m=g.encode(a.tau)
    count=int(np.prod(g.shape))*2*a.pairs
    print(f'{count} shots. Minimum {count*a.tr/60.:.2f} min plus transfers and indexing.')
    print(f'{a.pairs} pairs per point, TR {a.tr:g} s, echo {2*a.tau} us, average {a.span:g} us, taper {a.window:g}.')
    print(f'Carrier {a.hz} Hz, pulse {a.pulse} us. Measure both before any scan.')
    print('T pulse lengths (us)',*t)
    print('A pulse lengths (us)',*z)
    print('Motor offsets (half steps)',*m)
    if g.angles>1:
        print('Forward take-up before first view',a.takeup,'half steps. Zero is relative.')
    print('Nominal grid spacing',round(g.fov/g.radial,2),'mm in plane,',
          f'{g.fovz/g.axial:.2f} mm axial' if g.axial>1 else 'integrated depth')
    if a.track:print('Reference tracking enabled between views. Confirm a repeatable, tuned echo before using.')
    return count

class Capture:
    def __init__(self,a,dev):
        self.a=a;self.dev=dev;self.deadline=0
        self.file=a.out/'traces.u8'
        self.meta=a.out/'frames.csv'
        self.line=0
        self._data=self.file.open('xb')
        self._log=self.meta.open('x',newline='')
        self._writer=csv.writer(self._log)
        self._writer.writerow(['shot_index','seq','byte_offset','n','mode','hz','width_us','tau_us','t_us','a_us','phase','before_us','after_us','centre_us','first','dds','peak_code','clipped_fraction','angle','z','r','pair','I','Q','time_s','crc32'])
    def close(self):
        self._log.close()
        self._data.close()
    def one(self,s,point=(-1,-1,-1),pair=-1):
        time.sleep(max(0,self.deadline-time.monotonic()))
        self.deadline=time.monotonic()+self.a.tr
        f=self.dev.shot(s)
        offset=self._data.tell()
        self._data.write(f.samples.tobytes())
        iq=f.demod(self.a.span,self.a.offset)
        self._writer.writerow([self.line,f.number,offset,len(f.samples),*asdict(s).values(),f.centre,f.first_sample,f.step,f.peak,f.clipped,*point,pair,iq.real,iq.imag,time.time(),f'{zlib.crc32(f.samples):08x}'])
        self._data.flush();self._log.flush()
        self.line+=1
        if s.mode!=NOISE and f.peak>=3850:raise InstrumentError('Detector near full scale, power down and check tank voltage.')
        if s.mode in (NOISE,ECHO) and f.clipped>.002:
            raise InstrumentError('Over 0.2% ADC rail samples. Verify bias, RF recovery and interference.')
        return f,iq
    def pairs(self,s,point=(-1,-1,-1),monitor=False):
        self.ref=[]
        data=[]
        residual=[]
        for i in range(self.a.pairs):
            plus,pos=self.one(replace(s,phase=0),point,i)
            minus,neg=self.one(replace(s,phase=2),point,i)
            if monitor:self.ref.append([quadratures(f,self.a.offset) for f in (plus,minus)])
            data.append(.5*(pos-neg))
            residual.append(.5*(pos+neg))
        return np.mean(data),np.mean(residual),np.std(data,ddof=1)/np.sqrt(len(data)) if len(data)>1 else float('nan')

def to_file(dest,k,g,tau,label='hardware',window=.35):
    vol=reconstruct(k,g,tau,window=window)
    np.savez_compressed(dest.with_suffix('.npz'),k=k,volume=vol,geometry=json.dumps(asdict(g)),tau=tau,origin=label,window=window,phase_convention=SPATIAL_PHASE)
    save_view(dest.with_suffix('.png'),vol,g,'Spin echo' if label=='hardware' else 'Simulated spin echo',origin=label)
    return vol
def measure(a,dev,cap):
    mode={'noise':NOISE,'tune':TUNE,'fid':FID}.get(a.task,ECHO)
    s=Shot(mode,a.hz,a.pulse,a.tau)
    if a.task=='noise':
        raw=[];iq=[]
        for _ in range(a.pairs*2):
            f,q=cap.one(s)
            raw.append(f.samples);iq.append(q)
        y=np.concatenate(raw)
        print(f'Baseline {y.mean():.2f} counts, RMS about baseline {y.std():.3f}, min {y.min()}, max {y.max()}.')
        print(f'{a.span:g} us window, coherent mean {abs(np.mean(iq)):.4f}, complex RMS {np.std(iq):.4f} counts.')
        if not (65<y.mean()<190 and 0.6<y.std()<55):
            raise InstrumentError('Unusual noise or bias. Stop and verify the ADC, receiver and rails.')
    elif a.task=='fid':
        f,_=cap.one(replace(s,pre=100,post=600))
        print(f'Pulse and recovery trace saved. Detector {f.peak} counts. An early transient alone cannot identify resonance.')
    elif a.task=='echo':
        # Preserve timing controls on either side of the predicted echo.
        # This extends the ADC record only. Leave at least 210 us after the
        # trailing edge of the refocusing pulse, even at minimum tau.
        q,r,sem=cap.pairs(replace(s,pre=min(600,s.tau-s.width-210),post=600))
        print(f'Echo {q:.4f} counts, |echo| {abs(q):.4f}, common component {abs(r):.4f}, standard error {sem:.4f}.')
    elif a.task in ('sweep','nutation','tune'):
        if a.step<=0 or a.start>a.end:raise ValueError('Invalid sweep')
        rows=[]
        for n in range(a.start,a.end+1,a.step):
            u=replace(s,width=n) if a.task=='nutation' else replace(s,hz=n)
            if a.task=='tune':
                f,_=cap.one(u)
                rows.append([n,f.peak,0.,0.])
            else:
                q,r,sem=cap.pairs(u)
                rows.append([n,abs(q),abs(r),sem])
            print(*[round(float(x),4)for x in rows[-1]],flush=True)
        np.savetxt(a.out/'sweep.csv',rows,delimiter=',',header='setting,peak_counts,common_counts,sem',comments='')
        best=max(rows,key=lambda row:row[1])
        print('Largest response at',best[0],'. Compare with a repeat and an empty reference before using the result.')
    elif a.task=='scan':
        g=get_grid(a)
        total=describe(a,g)
        k=np.full(g.shape,np.nan+0j)
        raw_bg=k.copy()
        sem=np.zeros(g.shape,float)
        start=time.monotonic()
        index=0
        follow=Tracker(a.hz,a.track) if a.pairs>=MIN_PAIRS and abs(a.offset)<=25 else None
        carrier=a.hz
        if g.angles>1:take_up(dev,a)
        for angle,z,r,t,b,pos in g.order(a.tau):
            if pos!=index:
                dev.move(pos-index,a.period)
                index=pos
                time.sleep(.25)
            key=angle,z,r
            center_ref=(r==g.radial//2 and z==g.axial//2)
            if center_ref and follow:carrier=follow.hz
            v,bg,err=cap.pairs(replace(s,hz=carrier,t=t,a=b),key,monitor=bool(center_ref and follow))
            k[key]=spatial_iq(v);raw_bg[key]=bg;sem[key]=err
            if center_ref:
                if follow:
                    stat=follow.record(angle,cap.ref,last=angle==g.angles-1)
                    with (a.out/'reference.csv').open('a',newline='')as f:
                        log=csv.DictWriter(f,fieldnames=stat.keys())
                        if angle==0:log.writeheader()
                        log.writerow(stat)
                    print('Reference',carrier,'Hz, residual',round(stat['residual_Hz']),'Hz,',stat['quality'],flush=True)
                    if follow.warning:raise InstrumentError(follow.warning)
                print(f'View {angle+1}/{g.angles}, reference {abs(v):.3f}, SEM {err:.3f}',flush=True)
            np.savez_compressed(a.out/'shots.tmp.npz',k=k,common=raw_bg,sem=sem,geometry=json.dumps(asdict(g)),tau=a.tau,origin='hardware',window=a.window,phase_convention=SPATIAL_PHASE)
            (a.out/'shots.tmp.npz').replace(a.out/'shots.npz')
        dev.off()
        print(f'Saved {total} frames in {time.monotonic()-start:.1f} s')
        center=(slice(None),g.axial//2,g.radial//2)
        if a.pairs<2 or np.any(abs(k[center])<4*sem[center]):print('Caution. Weak or unverified angle references. Check the raw measurements.')
        to_file(a.out/'reconstruction',k,g,a.tau,window=a.window)

def main(a):
    if a.task=='presets':
        for key,p in PRESETS.items():
            print(f'{key:<13} {p.sample:<8} {p.grid.angles:2} angles   {p.grid.radial:2} radial   {p.grid.axial:2} axial   {p.duration()/60:6.2f} min')
        return
    if a.task=='preview':
        p=PRESETS[a.preset]
        source=Path(__file__).resolve().parents[1]/'engineering'/'results'/'virtual'/(a.preset+'.npz')
        with np.load(source,allow_pickle=False) as d:
            if str(d['origin'])=='hardware':raise ValueError('Expected an explicitly synthetic preview')
            if json.loads(str(d['geometry']))!=asdict(p.grid) or int(d['tau'])!=p.tau:raise ValueError('Example settings changed. Regenerate the simulated input.')
            a.out.mkdir(parents=True,exist_ok=False)
            path=a.out/(a.preset+'-'+a.model)
            print(f'Synthetic {p.sample}. {a.model} model. No USB activity.')
            to_file(path,d[a.model],p.grid,p.tau,'synthetic / '+a.model,p.window if a.window is None else a.window)
            print('Output',path.with_suffix('.png'))
        return
    if a.task=='ports':
        print(*list(ports()),sep='\n');return
    if a.task=='reconstruct':
        with np.load(a.input,allow_pickle=False) as d:
            if str(d['origin'])=='hardware' and ('phase_convention' not in d or str(d['phase_convention'])!=SPATIAL_PHASE):
                raise ValueError('This capture lacks the current spatial phase convention. Check raw ADC records before assigning directions.')
            g=Grid(**json.loads(str(d['geometry'])))
            win=float(d['window']) if 'window' in d else (.73 if 'recon_sampled' in d else .35)
            dest=a.out or a.input.with_name('reconstruction')
            if dest.with_suffix('.npz').resolve()==a.input.resolve():raise ValueError('Use --out with a different name to preserve the input.')
            to_file(dest,d['k'],g,int(d['tau']),str(d['origin']),win if a.window is None else a.window)
        return
    if a.task=='tour':check_motion(a)
    if a.task not in ('status','index','tour'):
        if a.pairs<1 or a.pairs>64 or not (.1<=a.tr<=60):raise ValueError('Use 1–64 pairs and TR between 0.1 and 60 s.')
        if not (5<=a.span<=200 and abs(a.offset)+a.span/2<=110):raise ValueError('Check the echo sampling window.')
        Shot(ECHO,a.hz,a.pulse,a.tau).command()
        if a.task in ('nutation','sweep','tune'):
            if a.step<=0 or a.start>a.end:raise ValueError('Invalid sweep')
            for value in (a.start,a.end):
                Shot(ECHO,a.hz,value,a.tau).command() if a.task=='nutation' else Shot(ECHO,value,a.pulse,a.tau).command()
        if a.task=='plan':describe(a,get_grid(a));return
        if a.task=='scan':get_grid(a)
    if not a.port:raise ValueError('Name the USB port explicitly using --port before the command.')
    if a.task not in ('noise','status') and not a.covered:raise ValueError('Powered operation requires an installed guard and --covered.')
    with Device(a.port,covered=a.covered) as dev:
        if a.task=='status':print(json.dumps(dev.hello(),indent=2));return
        if a.task=='index':dev.move(a.steps,a.period);print(dev.hello());return
        if a.task=='tour':tour(dev,a);return
        a.out.mkdir(parents=True,exist_ok=False)
        (a.out/'run.json').write_text(json.dumps({'instrument':dev.status,'args':vars(a),'origin':'hardware'},default=str,indent=2))
        cap=Capture(a,dev)
        try:measure(a,dev,cap)
        finally:cap.close()
        print('Output',a.out)
if __name__=='__main__':
    try:main(parse())
    except (ValueError,OSError,InstrumentError,KeyboardInterrupt) as e:
        print(f'Stopped. {e}',file=sys.stderr)
        sys.exit(1)
