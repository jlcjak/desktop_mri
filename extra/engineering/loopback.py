"""Exercise the console protocol, real sequence planner, ADC framing and host.

No instrument, hardware access, USB timing or untestable input is required.
Uses the actual C sequence planner, decodes the control words and RF bit waveform,
then emits synthetic ADC records from the existing forward model. The forward
model already incorporates excitation, relaxation and a finite receive window.
Averaged complex voltage is held over that window in this protocol test.
Thermal noise is filtered with a first-order small-signal chain. There is no
RF switching model, local interference, connector model or physical USB PHY.
All temporary records are private, labelled simulation and removed on exit.
"""
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import io, ctypes as C, subprocess, tempfile, json, hashlib, sys, functools
import numpy as np
from radio import receive
E=Path(__file__).parent.resolve()
F=E.parent/'firmware'
sys.path.insert(0,str(E.parent/'console'))
import leaf
from instrument import Shot,Device,ADC_HZ,SYS_HZ,InstrumentError
from presets import PRESETS
import verify_capture
OUT=E/'results'
ORIGIN='Simulation only. In-memory transport using the firmware C sequence planner.'
cshim="""
#include "sequence.h"
static plan_t plan;
int load_plan(const int *s, uint32_t *r) {
    shot_t shot={s[0],s[1],s[2],s[3],s[4],s[5],s[6],s[7],s[8]};
    if (!compile_plan(&shot,&plan)) return 0;
    r[0]=plan.first_sample; r[1]=plan.count; r[2]=plan.centre_us;
    r[3]=plan.dds_step; r[4]=plan.rf_words; r[5]=plan.gate_words;
    r[6]=plan.duration_us;
    return 1;
}
const uint32_t* gates(void){return plan.gate;}
const uint32_t* carrier(void){return plan.tx;}
"""
def build(tmp):
    file=tmp/'link.c'
    file.write_text(cshim)
    obj=tmp/'link.so'
    subprocess.run(['cc','-std=c11','-shared','-fPIC','-O2','-Wall','-Wextra','-Werror','-I',str(F),str(file),str(F/'sequence.c'),'-o',str(obj)],check=True)
    lib=C.CDLL(str(obj))
    lib.load_plan.argtypes=(C.POINTER(C.c_int),C.POINTER(C.c_uint32))
    lib.frame_check.argtypes=(C.c_char_p,C.c_int)
    lib.frame_check.restype=C.c_uint32
    lib.gates.restype=lib.carrier.restype=C.POINTER(C.c_uint32)
    return lib
@functools.lru_cache(maxsize=256)
def decode(lib,v):
    # Reconstruct the widths and relative phase from actual output bits.
    s=Shot(*v)
    buf=(C.c_uint32*7)()
    assert lib.load_plan((C.c_int*9)(*v),buf)
    first,n,centre,dds,words,ngates,dur=buf
    raw=C.cast(lib.gates(),C.POINTER(C.c_uint32))
    state=np.ctypeslib.as_array(raw,(ngates,))
    gates=((state[:,None]>>np.arange(0,30,3,dtype=np.uint32))&7).ravel()
    tx=np.ctypeslib.as_array(lib.carrier(),(words,))
    bits=np.unpackbits(tx.astype('<u4',copy=False).view(np.uint8),bitorder='little')
    assert first==22*(centre-s.pre) and n==22*(s.pre+s.post)
    assert centre==256+2*s.tau and ngates*10>=dur
    assert gates[-1]==0 and bits[-1]==0
    fired=np.flatnonzero(gates&1)
    assert len(fired)>0
    refocus=(centre+256)//2
    def width(mask):
        indices=np.flatnonzero(gates&mask)
        if not len(indices):return 0
        assert np.all(np.diff(indices)==1)
        early=(indices[0]<refocus)
        assert indices[0]==(256 if early else refocus)+210
        assert indices[-1]<(refocus if early else centre)-209
        return (-1 if early else 1)*len(indices)
    assert (width(2),width(4))==(s.t,s.a)
    windows=np.split(fired,np.flatnonzero(np.diff(fired)>1)+1)
    assert len(windows)==2
    phase=[]
    for ids,t,w,quad in zip(windows,[256,refocus],[s.width,2*s.width],[s.phase,1]):
        first_tick=132*t-66*w
        ticks=first_tick+np.arange(w*132)
        assert ids[0]*132<=ticks.min() and (ids[-1]+1)*132>ticks.max()
        # Positive square wave approximates sign(sin(phase)).
        freq=ticks*float(dds)*2.0**-32
        phasor=1j*np.mean((bits[ticks]*2.-1)*np.exp(-2j*np.pi*freq))*np.pi/2
        residual=phasor*np.exp(-1j*quad*np.pi/2)
        assert .975<abs(phasor)<1.025 and abs(np.angle(residual))<.04,(t,w,phasor)
        phase.append(np.angle(residual))
    return first,n,centre,dds,2*phase[1]-phase[0]
@functools.lru_cache(maxsize=80)
def wave(first,n,dds):
    t=(np.arange(n)+first-2.5)/ADC_HZ+1.5e-9
    return np.exp(2j*np.pi*t*dds*(SYS_HZ/2**32))
class Wire:
    def __init__(self,l,experiment,meta,k,seed,noise=True):
        self.lib=l;self.seq=0;self.armed=False;self.steps=0;self.usb=io.BytesIO()
        self.exp=experiment;self.k=k
        self.orders=list(self.exp.grid.order(experiment.tau))
        self.seed=seed;self.rng=np.random.default_rng(seed)
        self.max_angle=0.;self.max_move=0;self.packets=0
        self.lo=999;self.hi=-1
        self.meta=meta
        self.ghz=round(meta['centre_Hz'])
        self.mV=1.e3*(2.16986-.512329)/256
        self.bias=(1320.46-512.329)/self.mV
        self.noise=noise
        self.response=None
        self.off_commands=0
        self.raw_count=0
    def reset_input_buffer(self):self.usb=io.BytesIO()
    def read(self,n):return self.usb.read(n)
    def readline(self):return self.usb.readline()
    def close(self):assert self.armed is False
    def write(self,line):
        v=line.decode('ascii').strip()
        if not v:return
        if v=='HELLO':reply=f'LEAF 1 {SYS_HZ} {ADC_HZ} 1 {int(self.armed)} 1 {self.steps}\n'.encode()
        elif v=='OFF':
            self.off_commands+=1
            self.armed=False
            reply=b'OK OFF\n'
        elif v=='ARM COVERED':self.armed=True;reply=b'OK ARMED\n'
        elif v.startswith('MOVE '):
            q,p=map(int,v.split()[1:])
            assert self.armed and 0<q<=256 and p>=1800
            self.steps+=q;self.max_move=max(self.max_move,q)
            reply=f'OK MOVE {self.steps}\n'.encode()
        else:
            assert v.startswith('SHOT ') and self.armed
            reply=self.shot(tuple(map(int,v.split()[1:])))
        assert self.usb.read()==b''
        self.usb=io.BytesIO(reply)
    def shot(self,v):
        b,y,x,tr,ax,pos=self.orders[self.seq//(2*self.exp.pairs)]
        s=Shot(*v);self.seq+=1
        assert self.steps==pos+256*(self.exp.grid.angles>1)
        assert (s.mode,s.t,s.a,s.tau,s.phase)==(3,tr,ax,self.exp.tau,2*((self.seq+1)%2))
        assert s.hz==self.ghz and s.width==41
        first,n,centre,dds,phase=decode(self.lib,v)
        self.max_angle=max(self.max_angle,abs(phase))
        # The forward model stores the clockwise rotating-frame signal.
        # Mix the physical voltage onto the positive-frequency ADC carrier.
        val=self.k[b,y,x].conjugate()*np.exp(1j*phase)*(1.-s.phase)
        if self.response is None:
            f=np.maximum(1.,np.fft.rfftfreq(n,1./ADC_HZ))
            # The forward model records standard deviation *after* averaging
            # 2*pairs shots. Restore its one-shot density before filtering.
            hz_gain=abs(receive(f)/receive(self.ghz))
            sd=self.meta['sigma_mV_one_axis']*np.sqrt(self.exp.span*1.e-6*self.exp.pairs*ADC_HZ)
            self.response=hz_gain*sd
        noise=np.fft.irfft(np.fft.rfft(self.rng.normal(size=n))*self.response,n=n) if self.noise else 0
        analog=(val*wave(first,n,dds)).real+noise
        codes=np.rint(self.bias+analog/self.mV)
        self.lo=min(self.lo,int(codes.min()));self.hi=max(self.hi,int(codes.max()))
        raw=np.clip(codes,0,255).astype('u1').tobytes()
        self.raw_count+=n
        crc=self.lib.frame_check(raw,n)
        return f'DATA {self.seq} {n} {first} {centre} {dds} 1500 {crc:08x}\n'.encode()+raw+b'\n'
def single(folder,lib,name,noisy=True,seed=8102):
    target=PRESETS[name]
    origin=OUT/'virtual'/(name+'.npz')
    folder.mkdir()
    with np.load(origin,allow_pickle=False)as data:
        assert 'Synthetic' in str(data['origin'])
        model=data['pack'];pred=data['recon_pack']
        meta=json.loads(str(data['info']))
    link=Wire(lib,target,meta,model,seed,noisy)
    a=leaf.parse(['scan','--preset',name,'--hz',str(link.ghz),'--out',str(folder)])
    # Inject a memory link into the same USB protocol implementation.
    save=np.savez_compressed
    def labelled(p,**kw):
        kw['origin']=ORIGIN
        save(p,**kw)
    with Device('EMULATED',covered=True,link=link)as device:
        (folder/'run.json').write_text(json.dumps({'instrument':ORIGIN,'args':vars(a),'origin':ORIGIN},default=str))
        capture=leaf.Capture(a,device)
        try:
            with patch('leaf.time.sleep'),patch('numpy.savez_compressed',labelled),patch('leaf.save_view'),redirect_stdout(io.StringIO()):
                leaf.measure(a,device,capture)
        finally:capture.close()
    assert link.off_commands>=3 and not link.armed
    review=verify_capture.check(folder)
    assert review['source']==ORIGIN
    with np.load(folder/'shots.npz',allow_pickle=False)as raw,np.load(folder/'reconstruction.npz',allow_pickle=False)as r:
        assert str(raw['origin'])==str(r['origin'])==ORIGIN
        q=raw['k']*link.mV; got=r['volume']*link.mV
    assert np.isfinite(got).all()
    err=q-model
    expected=meta['sigma_mV_one_axis']
    corr=float(np.corrcoef(got.real.ravel(),pred.real.ravel())[0,1])
    nrms=float(np.linalg.norm(err)/np.linalg.norm(model))
    thermal=float(np.mean(abs(err)**2)**.5/np.sqrt(2)/expected)
    result=dict(target_source=origin.name,noise=noisy,seed=seed,shape=review['verified_shape'],frames=link.seq,adc_bytes=link.raw_count,off_commands=link.off_commands,
        steps_with_takeup=link.steps,range_counts=[link.lo,link.hi],max_RF_phase_error_deg=float(np.degrees(link.max_angle)),
        normalized_k_error=nrms,error_over_noise_prediction=thermal,correlation_to_noiseless_signal=corr,
        max_clipped_fraction=review['max_clipped'],reference_flags=review.get('reference_flags',[]))
    print(name,noisy,link.seq,link.steps,link.lo,link.hi,'kError',round(nrms,4),'vs noise',round(thermal,4),'corr',round(corr,4),flush=True)
    assert link.seq==np.prod(target.grid.shape)*target.pairs*2 and link.raw_count==link.seq*6600
    assert link.lo>=2 and link.hi<254
    return result
def run():
    report=dict(method=ORIGIN,limits=__doc__,tests={})
    with tempfile.TemporaryDirectory()as d:
        path=Path(d)
        lib=build(path)
        cases=['profile','tube','disk','cross','volume','control']
        for i,name in enumerate(cases):
            report['tests'][name]=single(path/name,lib,name,True,8102+i)
        # Quantization can bias small echoes at a fixed phase without dither.
        report['tests']['tube_without_noise']=single(path/'fixed',lib,'tube',False)
        report['plans']=decode.cache_info().misses
        report['total_frames']=sum(t['frames']for t in report['tests'].values())
        report['total_bytes']=sum(t['adc_bytes']for t in report['tests'].values())
    inputs=[F/'sequence.c',F/'sequence.h',Path(__file__).resolve(),*[E.parent/'console'/k for k in ('leaf.py','imaging.py','verify_capture.py','drift.py','presets.py','instrument.py')]]
    inputs+=[OUT/'virtual'/(k+'.npz')for k in cases]
    report['source_hashes']={str(p.relative_to(E.parent)):hashlib.sha256(p.read_bytes()).hexdigest()for p in inputs}
    (OUT/'loopback.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':run()
