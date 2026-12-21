"""USB framing and synthetic image tests without a live device."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from dataclasses import replace
from io import BytesIO
import zlib
import numpy as np
from instrument import *
from imaging import Grid,reconstruct

class FakeUSB:
    def __init__(self):
        self.commands=[];self.reader=BytesIO();self.count=0;self.power=True;self.bad=False
    def reset_input_buffer(self):self.reader=BytesIO()
    def close(self):pass
    def write(self,line):
        v=line.decode().strip()
        if not v:return
        self.commands.append(v)
        if v=='HELLO':data=f'LEAF 1 {SYS_HZ} {ADC_HZ} 1 0 1 0\n'.encode()
        elif v=='ARM COVERED':data=b'OK ARMED\n' if self.power else b'ERR POWER\n'
        elif v=='OFF':data=b'OK OFF\n'
        elif v.startswith('MOVE'):
            self.count+=int(v.split()[1]);data=f'OK MOVE {self.count}\n'.encode()
        else:
            assert v.startswith('SHOT ')
            s=Shot(*map(int,v.split()[1:]))
            n=22*(s.pre+s.post)
            centre=256+(2*s.tau if s.mode==ECHO else 0)
            first=(centre-s.pre)*22
            step=round(s.hz*2**32/SYS_HZ)
            k=np.arange(n)+first-2.5+.033
            raw=np.rint(125+10*np.cos(2*np.pi*k*s.hz/ADC_HZ+np.pi*s.phase/2)).astype('u1').tobytes()
            seq=sum(c.startswith('SHOT') for c in self.commands)
            data=f'DATA {seq} {n} {first} {centre} {step} 211 {zlib.crc32(raw)^int(self.bad):08x}\n'.encode()+raw+b'\n'
        self.reader=BytesIO(data)
    def read(self,n):return self.reader.read(n)
    def readline(self):return self.reader.readline()

class Tests(unittest.TestCase):
    def test_tour(self):
        import leaf
        for steps in (4075.77,4096.):
            u=FakeUSB()
            args=SimpleNamespace(period=2350,steps=steps,takeup=256)
            with patch('leaf.time.sleep'),patch('builtins.print'),Device('',covered=True,link=u) as dev:
                leaf.tour(dev,args)
            moves=[int(t.split()[1]) for t in u.commands if t.startswith('MOVE')]
            self.assertEqual(len(moves),17)
            self.assertEqual(moves[0],256)
            self.assertEqual(sum(moves[1:]),round(steps))
            self.assertFalse(any(t.startswith('SHOT') for t in u.commands))
            self.assertEqual(u.commands[-1],'OFF')
        with self.assertRaises(ValueError):leaf.check_motion(SimpleNamespace(takeup=2000,steps=4096,period=2350))
    def test_move(self):
        u=FakeUSB()
        with Device('',covered=True,link=u) as dev:
            dev.move(526)
            self.assertEqual(u.count,526)
            self.assertRaises(ValueError,dev.move,-1)
            self.assertEqual(sum(m.startswith('MOVE') for m in u.commands),3)
        self.assertEqual(u.commands[-1],'OFF')
    def test_guard(self):
        u=FakeUSB()
        with Device('',link=u)as dev:
            self.assertRaises(InstrumentError,dev.shot,Shot(mode=ECHO))
            self.assertRaises(InstrumentError,dev.move,1)
            self.assertAlmostEqual(dev.shot(Shot()).demod().real,10,delta=.1)
        self.assertFalse(any(c.startswith('ARM')for c in u.commands))
    def test_external(self):
        u=FakeUSB();u.power=False
        with Device('',covered=True,link=u) as dev:
            self.assertRaises(InstrumentError,dev.shot,Shot(mode=ECHO))
        self.assertFalse(any(c.startswith('SHOT') for c in u.commands))
    def test_stream(self):
        u=FakeUSB()
        with Device('',covered=True,link=u)as dev:
            for ph in range(4):
                z=dev.shot(Shot(ECHO,phase=ph)).demod()
                self.assertAlmostEqual(abs(z-10*(1j**ph)),0,delta=.07)
            u.bad=True
            self.assertRaises(InstrumentError,dev.shot,Shot(ECHO))
    def test_bounds(self):
        for kw in (dict(mode=NOISE,t=1),dict(mode=ECHO,pre=1000),dict(mode=ECHO,t=4000),dict(mode=FID,phase=-1),dict(width=99)):
            self.assertRaises(ValueError,Shot(**kw).command)
        self.assertRaises(ValueError,Grid(radial=65).encode,1900)
    def test_xyz(self):
        g=Grid(angles=28,radial=15,axial=9)
        kx,ky,kz=g.coordinates(2200)
        x,y,z=4.8,-3.2,24/9
        k=np.exp(-2j*np.pi*((x*kx+y*ky)[:,None,:]+(z+g.axial_origin)*kz[None,:,None]))
        k*=np.exp(1j*np.linspace(-2,2,g.angles))[:,None,None]
        v=reconstruct(k,g,2200)
        self.assertEqual(np.unravel_index(v.real.argmax(),v.shape),(5,5,10))
        self.assertLess(np.max(abs(v.imag)),1e-10)
    def test_projection(self):
        g=Grid(angles=1,radial=15,axial=1,transverse_x=0)
        ky=g.coordinates(2200)[1]
        k=np.exp(-2j*np.pi*ky[:,None,:]*3.2)
        v=reconstruct(k,g,2200)
        self.assertEqual(v.real.argmax(),9)
        k[0,0,1]=np.nan
        self.assertRaises(ValueError,reconstruct,k,g,2200)
    def test_angle_quantization(self):
        g=Grid(angles=25,radial=15,axial=9)
        t,a,pos=g.encode(2300)
        self.assertLess(abs(pos/g.steps*360-np.arange(g.angles)*180/g.angles).max(),.05)
        self.assertTrue(np.all(t==-t[::-1]) and np.all(a==-a[::-1]))
        self.assertEqual(len(list(g.order(2300))),np.prod(g.shape))
if __name__=='__main__':unittest.main()
