"""Re-read raw USB captures, check framing, and compare coherent echoes.
No board access. Use --empty with a repeat of the exact same echo command
on an empty carrier, with unchanged tuning and positioning.
"""
from pathlib import Path
from dataclasses import asdict
import argparse, csv, json, zlib
import numpy as np
from instrument import Shot,Frame,ECHO,NOISE,SYS_HZ,spatial_iq,SPATIAL_PHASE
from imaging import Grid,reconstruct
from drift import Tracker,quadratures,MIN_PAIRS

def frames(folder):
    folder=Path(folder)
    prev=None
    with (folder/'frames.csv').open(newline='') as f,(folder/'traces.u8').open('rb') as stream:
        for i,row in enumerate(csv.DictReader(f)):
            def value(k):return int(row[k])
            if value('byte_offset')!=stream.tell() or value('shot_index')!=i:
                raise ValueError(f'Bad archive offset at frame {i}')
            seq=value('seq')
            if prev is not None and seq!=((prev+1)&0xffffffff):raise ValueError(f'Dropped frame at {i}')
            prev=seq
            s=Shot(*(value(k)for k in ('mode','hz','width_us','tau_us','t_us','a_us','phase','before_us','after_us')))
            s.command()
            t=256+(2*s.tau if s.mode==ECHO else 0)
            if value('centre_us')!=t or value('first')!=22*(t-s.pre):raise ValueError('Wrong time base')
            n=value('n')
            if n!=(s.pre+s.post)*22 or abs(value('dds')*SYS_HZ/2**32-s.hz)>.016:raise ValueError('Frame length or frequency mismatch')
            raw=stream.read(n)
            if len(raw)!=n:raise ValueError(f'Missing payload for frame {i}')
            if 'crc32' not in row:raise ValueError('No saved checksum for this trace')
            if zlib.crc32(raw)!=int(row['crc32'],16):raise ValueError(f'Corrupt stored frame {i}')
            yield row,Frame(s,seq,value('first'),t,value('dds'),value('peak_code'),np.frombuffer(raw,dtype='u1'))
        if stream.read(1):raise ValueError('Unindexed bytes at end of capture')

def reduce_run(folder):
    folder=Path(folder)
    info=json.loads((folder/'run.json').read_text())
    a=info['args']
    data=[]
    for row,f in frames(folder):
        z=f.demod(a['span'],a['offset'])
        if abs(z-complex(float(row['I']),float(row['Q'])))>1e-6:
            raise ValueError('Saved demodulation disagrees with raw trace')
        # Keep two complex numbers per reference. Long scans stay bounded
        # without retaining the high-rate raw samples in memory.
        ref=None
        if a['task']=='scan' and a['pairs']>=MIN_PAIRS and abs(a['offset'])<=25 and not (f.shot.t or f.shot.a):
            ref=quadratures(f,a['offset'])
        data.append((row,f.shot,z,f.clipped,f.peak,ref))
    if not data:raise ValueError('No complete traces')
    return a,data,info['origin']

def pairs(a,series):
    if len(series)!=a['pairs']*2:raise ValueError('Incomplete pair sequence')
    p=[]
    for i,(f,h) in enumerate(zip(series[::2],series[1::2])):
        af,sh=f[0],f[1]
        if sh.phase!=0 or h[1].phase!=2 or int(af['pair'])!=i or int(h[0]['pair'])!=i:
            raise ValueError('Invalid phase cycle')
        if (asdict(sh)|{'phase':2})!=asdict(h[1]):raise ValueError('Pair parameters changed')
        p.append((f[2]-h[2])*.5)
    return np.asarray(p)
def sem(a):
    # Complex standard error. It includes both quadratures and is intentionally
    # conservative when judging the phase-cycled central signal.
    return float(np.std(a,ddof=1)/np.sqrt(len(a))) if len(a)>1 else float('nan')

def check(folder,empty=None):
    a,d,origin=reduce_run(folder)
    review=dict(source=origin,task=a['task'],traces=len(d),
                max_clipped=max(x[3]for x in d),max_detector=max(x[4]for x in d))
    if empty and a['task']!='echo':raise ValueError('Use --empty with an echo capture')
    if a['task']=='scan':
        g=Grid(**{k:a[k]for k in asdict(Grid())})
        q=np.full(g.shape,np.nan+0j)
        stride=a['pairs']*2
        if len(d)!=int(np.prod(g.shape))*stride:raise ValueError('Partial scan. Only the raw frames are preserved.')
        carrier=a['hz']
        track=a.get('track',False)
        if track and (a['pairs']<MIN_PAIRS or abs(a['offset'])>25 or g.angles<2):raise ValueError('Invalid tracking parameters')
        follow=Tracker(carrier,track) if a['pairs']>=MIN_PAIRS and abs(a['offset'])<=25 else None
        for j,(b,y,x,t,u,_) in enumerate(g.order(a['tau'])):
            seq=d[j*stride:(j+1)*stride]
            if follow and y==g.axial//2 and x==g.radial//2:
                carrier=follow.hz
                follow.record(b,np.array([p[5]for p in seq]).reshape(-1,2,2),last=b==g.angles-1)
                if follow.warning:raise ValueError('Scan would have stopped on this reference')
            if any(tuple(int(row[key])for key in ('angle','z','r'))!=(b,y,x) or
                   s.t!=t or s.a!=u or s.tau!=a['tau'] or s.hz!=carrier or s.width!=a['pulse'] or s.mode!=ECHO
                   for row,s,*_ in seq):raise ValueError('Coordinates disagree with acquisition order')
            q[b,y,x]=spatial_iq(pairs(a,seq).mean())
        if follow:
            p=Path(folder)/'reference.csv'
            if track or p.exists():
                with p.open(newline='')as f:doc=list(csv.DictReader(f))
                if doc!=[{k:str(v)for k,v in row.items()}for row in follow.history]:raise ValueError('Unexpected frequency log')
            review['reference_checks']=len(follow.history)
            review['reference_flags']=[r['view'] for r in follow.history if r['quality']!='ok']
            review['carrier_hz']=[r['used_Hz'] for r in follow.history]
        with np.load(Path(folder)/'shots.npz',allow_pickle=False) as pack:
            if 'phase_convention' not in pack or str(pack['phase_convention'])!=SPATIAL_PHASE:raise ValueError('Unverified spatial sign in stored k-space')
            if not np.allclose(pack['k'],q,atol=1.e-7):raise ValueError('Acquired k-space differs')
        v=reconstruct(q,g,a['tau'],window=a['window'])
        with np.load(Path(folder)/'reconstruction.npz',allow_pickle=False) as pack:
            if 'phase_convention' not in pack or str(pack['phase_convention'])!=SPATIAL_PHASE:raise ValueError('Unverified spatial sign in reconstruction')
            if not np.allclose(v,pack['volume'],atol=1.e-7):raise ValueError('Reconstruction differs')
        review['verified_shape']=list(v.shape)
    elif a['task']=='echo':
        z=pairs(a,d)
        review.update(magnitude_counts=float(abs(z.mean())),complex_sem_counts=sem(z))
        if empty:
            b,e,reference_origin=reduce_run(empty)
            if origin!=reference_origin:raise ValueError('Reference provenance mismatch')
            for key in ('task','hz','pulse','tau','span','offset','tr'):
                if a[key]!=b[key]:raise ValueError('Reference mismatch in '+key)
            blank=pairs(b,e)
            if min(len(z),len(blank))<2:raise ValueError('Repeat with at least two pairs in each capture')
            delta=abs(z.mean()-blank.mean())
            err=np.hypot(sem(z),sem(blank))
            review.update(empty_magnitude_counts=float(abs(blank.mean())),difference_counts=float(delta),
                          combined_sem_counts=float(err),difference_over_sem=float(delta/err) if err else None)
    if a['task']=='noise':
        z=np.array([p[2]for p in d])
        review.update(mean_pickup_counts=float(abs(z.mean())),coherent_rms_counts=float(z.std()))
    return review
if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__)
    app.add_argument('capture',type=Path)
    app.add_argument('--empty',type=Path)
    args=app.parse_args()
    try:
        r=check(args.capture,args.empty)
        if 'complex_sem_counts' in r and np.isnan(r['complex_sem_counts']):r['complex_sem_counts']=None
        print(json.dumps(r,indent=2,allow_nan=False))
        if args.empty:print('A repeatable difference alone cannot establish that the signal is from the sample. Repeat after changing echo time and sample position.')
    except (ValueError,OSError,KeyError) as e:app.error(str(e))
