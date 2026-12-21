"""Drift and procurement tolerances, no hardware access."""
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import csv,unittest,io,zlib,numpy as np
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
import leaf,verify_capture,check_ties
from instrument import ADC_HZ,SYS_HZ,Frame,Shot,ECHO,Device,InstrumentError
from drift import Tracker,quadratures,estimate
from test_instrument import FakeUSB

def tone(s,detune,amp=12,noise=.25,rng=None,envelope_us=208):
    if rng is None:rng=np.random.default_rng(16)
    n=22*(s.pre+s.post)
    t0=256+2*s.tau
    t=np.arange(n)/ADC_HZ-s.pre*1e-6-2.5/ADC_HZ+.0015e-6
    step=round(s.hz*2**32/SYS_HZ)
    ph=2*np.pi*(t+t0*1e-6)*step*SYS_HZ/2**32+np.pi*s.phase/2+.451
    y=125+amp*np.cos(ph+2*np.pi*detune*t)*np.exp(-.5*(t/(envelope_us*1e-6))**2)+rng.normal(0,noise,n)
    return Frame(s,13,22*(t0-s.pre),t0,step,400,np.clip(np.round(y),0,255).astype('u1'))
def makeq(f,pairs=6,envelope_us=208):
    rng=np.random.default_rng(1442)
    return np.array([[quadratures(tone(Shot(ECHO,phase=j),f,rng=rng,envelope_us=envelope_us))for j in (0,2)]for _ in range(pairs)])
class MovingLine(FakeUSB):
    def write(self,line):
        v=line.decode().strip()
        if not v.startswith('SHOT '):return super().write(line)
        s=Shot(*map(int,v.split()[1:]))
        self.commands.append(v)
        seq=sum(msg.startswith('SHOT ')for msg in self.commands)
        detune=1536509+700+int(300*(seq-1)//24)-s.hz
        f=tone(s,detune,rng=np.random.default_rng(seq))
        raw=f.samples.tobytes()
        data=f'DATA {seq} {len(raw)} {f.first_sample} {f.centre} {f.step} 400 {zlib.crc32(raw):08x}\n'.encode()+raw+b'\n'
        self.reader=io.BytesIO(data)
class Tests(unittest.TestCase):
    def test_slope_sign(self):
        for hz in [-2700,-1700,-630,0,180,1800,2710]:
            flat=estimate(makeq(hz,envelope_us=1e8))
            self.assertAlmostEqual(flat['residual_Hz'],hz,delta=8.)
            # Finite echo weighting shifts the effective time of a half-window
            # towards the centre. Compare with a separately integrated envelope.
            t=np.linspace(8.e-6,88.e-6,8193)
            z=np.sum(np.exp(-.5*(t/.000208)**2+2j*np.pi*hz*t))
            predicted=np.angle(z)/np.pi/96.e-6
            r=estimate(makeq(hz))
            self.assertAlmostEqual(r['residual_Hz'],predicted,delta=8.)
        self.assertRaises(ValueError,quadratures,tone(Shot(ECHO,t=11),0))
        self.assertRaises(ValueError,quadratures,tone(Shot(ECHO),0),26.)
        self.assertRaises(ValueError,estimate,makeq(2000,2))
    def test_uncertain(self):
        a=Tracker(1536509,True)
        for k in range(3):
            r=a.record(k,np.ones((4,2,2),complex))
            self.assertEqual(a.hz,a.base)
            self.assertEqual(r['quality'],'weak reference')
        self.assertTrue(a.warning)
        self.assertRaises(InstrumentError,a.record,3,makeq(0))
        self.assertEqual(estimate(makeq(50)+2000.)['quality'],'strong common pickup')
    def test_limits(self):
        a=Tracker(1536509,True)
        a.record(0,makeq(2200))
        self.assertEqual(a.hz-a.base,850)
        self.assertRaises(ValueError,a.record,2,makeq(100))
        a.record(1,makeq(-3000))
        self.assertTrue(a.warning)
        a=Tracker(1999900,True)
        a.record(0,makeq(1250))
        self.assertTrue(a.warning)
        a=Tracker(1536509,True)
        for i in range(6):a.record(i,makeq(2000))
        self.assertTrue(a.warning)
        self.assertLessEqual(abs(a.hz-a.base),5000)
    def test_replay(self):
        for tracking in [False,True]:
            with TemporaryDirectory()as d:
                u=MovingLine()
                out=Path(d)/'data'
                a=leaf.parse(['--port','offline','--covered','scan','--angles','5','--radial','3','--pairs','4','--out',str(out)]+(['--track']if tracking else []))
                with patch.object(leaf,'Device',side_effect=lambda p,covered:Device(p,covered=covered,link=u)),patch('leaf.time.sleep'),redirect_stdout(io.StringIO()):
                    leaf.main(a)
                self.assertEqual(sum(cmd.startswith('SHOT ')for cmd in u.commands),120)
                self.assertEqual(u.commands[-1],'OFF')
                review=verify_capture.check(out)
                freqs=review['carrier_hz']
                self.assertEqual(len(freqs),5)
                self.assertEqual(freqs[0],1536509)
                self.assertEqual(len(set(freqs))>1,tracking)
                self.assertEqual(review['reference_flags'],[])
                path=out/'reference.csv'
                path.write_text(path.read_text().replace('1536509','1512345',1))
                self.assertRaises(ValueError,verify_capture.check,out)
    def test_track_plan(self):
        for x in [['--pairs','3'],['--pairs','4','--offset','-26'],['--preset','profile']]:
            self.assertRaises(ValueError,leaf.main,leaf.parse(['plan','--track']+x))
    def test_ties(self):
        with TemporaryDirectory()as d,redirect_stdout(io.StringIO()):
            q=Path(d)/'ties.csv'
            for rod in (199.,200.,205.):
                with q.open('w',newline='')as f:
                    c=csv.writer(f)
                    c.writerow(check_ties.FIELDS)
                    c.writerows([key,rod,191,.5,.5,3.2,3.2]for key in ('UL','UR','LL','LR'))
                self.assertEqual(check_ties.run(q),rod>=200.)
            self.assertRaises(ValueError,check_ties.run,Path(__file__).with_name('ties.csv'))
if __name__=='__main__':unittest.main()
