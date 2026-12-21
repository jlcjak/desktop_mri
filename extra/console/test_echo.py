"""Replay water and empty phase pairs at two delays with competing timing models."""
import io,json,tempfile,unittest,zlib
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
import numpy as np
from instrument import Shot,Device,ADC_HZ
from test_instrument import FakeUSB
import leaf,check_echo as check

class Link(FakeUSB):
    def __init__(self,mode,seed):
        super().__init__()
        self.mode=mode
        self.rng=np.random.default_rng(seed)
    def write(self,line):
        super().write(line)
        if not line.startswith(b'SHOT '):return
        shot=Shot(*map(int,line.split()[1:]))
        header=self.reader.readline().decode().split()
        n,first=int(header[2]),int(header[3])
        ticks=np.arange(n)+first-2.5+.033
        phase=2*np.pi*ticks*shot.hz/ADC_HZ+np.pi*shot.phase/2
        # The high component is independent of pulse polarity and should cancel.
        common=5*np.sin(ticks*2*np.pi*(shot.hz+1100)/ADC_HZ+.6)
        t=ticks/22.-(256+shot.tau)
        if self.mode=='water':sig=1.8*np.exp(-.5*((t-shot.tau)/132)**2)
        elif self.mode=='fixed':sig=1.8*np.exp(-.5*((t-1550)/132)**2)
        elif self.mode=='broad':sig=1.8
        else:sig=0.
        noisy=127+common+sig*np.cos(phase)+self.rng.normal(0,4,n)
        raw=np.rint(noisy).astype('u1').tobytes()
        header[-1]=f'{zlib.crc32(raw):08x}'
        self.reader=io.BytesIO((' '.join(header)+'\n').encode()+raw+b'\n')

class Timing(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.i=0
    def capture(self,mode,tau,pulse=41):
        self.i+=1
        dest=self.root/f'{mode}-{self.i}'
        link=Link(mode,266+self.i)
        a=leaf.parse('--port emulated --covered echo --pairs 12 --tr 1.2 --tau'.split()+[str(tau),'--out',str(dest),'--pulse',str(pulse)])
        with patch.object(leaf,'Device',side_effect=lambda p,covered:Device(p,covered=covered,link=link)),patch('leaf.time.sleep'),redirect_stdout(io.StringIO()):
            leaf.main(a)
        self.assertEqual(len([s for s in link.commands if s.startswith('SHOT ')]),24)
        self.assertFalse([s for s in link.commands if s.startswith('MOVE')])
        self.assertEqual(link.commands[-1],'OFF')
        return dest
    def test_timing(self):
        dry=self.capture('empty',1550)
        wet=self.capture('water',1550)
        blank=self.capture('empty',1900)
        other=self.capture('water',1900)
        runs=[dry,wet,blank,other]
        r=check.analyze(runs)
        self.assertFalse(r['warnings'])
        self.assertEqual([x['echo_us'] for x in r['runs']],[3100,3800])
        for x in r['runs']:
            self.assertLess(abs(r['offset_axis_us'][np.argmax(x['difference_counts'])]),35)
            self.assertGreater(x['timing_margin'],3)
        check.chart(r,self.root/'timing.png')
        self.assertGreater((self.root/'timing.png').stat().st_size,30000)
        self.assertRaises(FileExistsError,check.chart,r,self.root/'timing.png')
        self.assertRaisesRegex(ValueError,'separate',check.analyze,runs[:3]+[wet])
        self.assertRaisesRegex(ValueError,'empty then water',check.analyze,[wet,blank,dry,other])
        self.assertRaisesRegex(ValueError,'setting',check.analyze,runs[:3]+[self.capture('water',1900,pulse=43)])
        info=other/'run.json'
        doc=json.loads(info.read_text())
        doc['args']['tau']=1560
        info.write_text(json.dumps(doc))
        self.assertRaisesRegex(ValueError,'disagree',check.analyze,runs)
    def test_spurious_signals(self):
        a,b=[self.capture('empty',tau)for tau in (1550,1900)]
        for mode in ('empty','fixed','broad'):
            r=check.analyze([a,self.capture(mode,1550),b,self.capture(mode,1900)])
            self.assertTrue(r['warnings'],mode)
        r=check.analyze([self.capture('water',1550),self.capture('water',1550),b,self.capture('water',1900)])
        self.assertIn('empty tube',' '.join(r['warnings']))
    def test_short_delay(self):
        r=self.capture('empty',650,pulse=90)
        h=list(check.frames(r))
        self.assertEqual(h[0][1].shot.pre,350)
        self.assertRaisesRegex(ValueError,'wide timing',check.read,r)
if __name__=='__main__':unittest.main()
