"""Axial response, including three mocked USB acquisitions and replay from the saved ADC bytes."""
import unittest, io, zlib, tempfile
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import numpy as np
from test_instrument import FakeUSB
from instrument import Shot,Device,ADC_HZ
from imaging import Grid,GAMMA
import check_depth as check, leaf

class ProfileLink(FakeUSB):
    def __init__(self,z):
        super().__init__()
        self.z=z
        self.rng=np.random.default_rng(int(z+120))
    def write(self,line):
        super().write(line)
        if not line.startswith(b'SHOT '):return
        s=Shot(*map(int,line.split()[1:]))
        header=self.reader.readline().decode().split()
        n,first=int(header[2]),int(header[3])
        k=GAMMA*7.85*s.a*1.e-12
        t=np.arange(n)+first-2.5+.033
        # Higher |B| during a positive post-refocusing lobe increases the
        # phase of the real voltage waveform at the ADC.
        wave=2*np.pi*t*s.hz/ADC_HZ+np.pi*s.phase/2+2*np.pi*k*self.z
        noisy=125+16*np.cos(wave)+self.rng.normal(0,2,n)
        raw=np.rint(noisy).astype('u1').tobytes()
        header[-1]=f'{zlib.crc32(raw):08x}'
        self.reader=io.BytesIO((' '.join(header)+'\n').encode()+raw+b'\n')
class ABA(unittest.TestCase):
    def test_move(self):
        g=Grid(angles=1,radial=1,axial=7,fovz=48)
        k=g.coordinates(1550)[2]
        def run(a,b,c,ss=.05):
            v=np.exp(-2j*np.pi*k[None,None,:,None]*np.array([a,b,c])[:,None,None,None])
            return check.compare(g,1550,v,np.full(v.shape,ss))
        s=run(-5,5,-5)
        self.assertAlmostEqual(s['response_mm'],10.,places=6)
        self.assertFalse(s['warnings'])
        for z in [(0,0,0),(0,6,-4),(-5,6.8,-5),(3,-1,3),(0,5,0,.4)]:
            self.assertTrue(run(*z)['warnings'])
    def test_replay(self):
        with tempfile.TemporaryDirectory()as d:
            paths=[]
            for i,z in enumerate((-5.0,5.0,-5.0)):
                dest=Path(d)/str(i)
                link=ProfileLink(z)
                a=leaf.parse('--port emulated --covered scan --preset profile --radial 1 --axial 7 --fovz 48 --tau 1550 --pairs 10 --out'.split()+[str(dest)])
                with patch.object(leaf,'Device',side_effect=lambda p,covered:Device(p,covered=covered,link=link)),patch('leaf.time.sleep'),redirect_stdout(io.StringIO()):
                    leaf.main(a)
                self.assertEqual(len([s for s in link.commands if s.startswith('SHOT ')]),140)
                self.assertFalse([s for s in link.commands if s.startswith('MOVE')])
                self.assertEqual(link.commands[-1],'OFF')
                paths.append(dest)
            self.assertRaises(ValueError,check.analyze,paths[:2]+paths[:1])
            r=check.analyze(paths)
            self.assertAlmostEqual(r['response_mm'],10.,delta=.1)
            self.assertAlmostEqual(r['return_error_mm'],0.,delta=.1)
            self.assertFalse(r['warnings'])
            self.assertEqual(len(r['profiles'][2]),7)
if __name__=='__main__':unittest.main()
