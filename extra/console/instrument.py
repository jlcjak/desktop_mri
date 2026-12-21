"""USB-CDC protocol and coherent spin-echo reduction. No automatic port selection."""
from __future__ import annotations
from dataclasses import dataclass
import time,zlib,math
from typing import Optional
import numpy as np
import serial
import serial.tools.list_ports

SYS_HZ=132_000_000
ADC_HZ=22_000_000
NOISE,TUNE,FID,ECHO=range(4)
SPATIAL_PHASE='exp(-i 2pi k.r) from positive-frequency ADC phasors'
def spatial_iq(adc_iq):
    """Convert voltage I/Q to the negative Fourier exponent used for imaging.

    Frame.demod measures cos(w t + phase) as exp(+i phase). A positive
    increment in |B| after refocusing advances that phase. Before refocusing
    its sign is reversed. The spatial forward kernel uses the other sign.
    Never apply this to early/late frequency tracking or the raw frame log.
    """
    return np.conj(adc_iq)
class InstrumentError(RuntimeError):pass

@dataclass(frozen=True)
class Shot:
    mode:int=NOISE
    hz:int=1_536_509
    width:int=40
    tau:int=1900
    t:int=0
    a:int=0
    phase:int=0
    pre:int=120
    post:int=180

    def command(self):
        values=(self.mode,self.hz,self.width,self.tau,self.t,self.a,self.phase,self.pre,self.post)
        if any(int(v)!=v for v in values):raise ValueError('Use integral units.')
        if not (0<=self.mode<=3 and 1_100_000<=self.hz<=2_000_000 and 2<=self.width<=90
                and 650<=self.tau<=2600 and max(abs(self.t),abs(self.a))<=self.tau-420 and 0<=self.phase<=3
                and 0<=self.pre<=(600 if self.mode==ECHO else 192) and 16<=self.post<=600):
            raise ValueError(f'Outside sequence bounds {self!r}')
        if self.mode!=ECHO and (self.t or self.a):raise ValueError('Gradients require a spin echo.')
        return 'SHOT '+' '.join(str(int(v)) for v in values)
@dataclass
class Frame:
    shot:Shot
    number:int
    first_sample:int
    centre:int
    step:int
    peak:int
    samples:np.ndarray
    @property
    def clipped(self):
        return float(np.mean((self.samples<=1)|(self.samples>=254)))
    @property
    def carrier(self):
        return self.step*(SYS_HZ/2**32)
    @property
    def time_us(self):
        # The ADC data delayed by 2.5 periods is launched at the rising edge.
        # Approximate analog aperture shift, with the remaining fixed phase
        # absorbed by the acquired central reference. Calibrate on a scope.
        return (np.arange(len(self.samples),dtype=float)+self.first_sample-2.5)/22.+.0015
    def demod(self,span=50,offset=0):
        use=np.abs(self.time_us-(self.centre+offset))<=span/2
        y=self.samples[use].astype(float)
        if y.size<32:raise ValueError('Window outside captured data')
        ph=(self.time_us[use]*1e-6)*(2*np.pi*self.carrier)
        # Least-squares I/Q with a separate DC coefficient, valid off a Fourier bin.
        i,q,_=np.linalg.lstsq(np.c_[np.cos(ph),-np.sin(ph),np.ones(y.size)],y,rcond=None)[0]
        return complex(i,q)

def ports():
    for item in serial.tools.list_ports.comports():
        if item.vid==0x2e8a and item.pid==0x000a:yield item.device

class Device:
    def __init__(self,port,*,covered=False,link=None):
        self.io=link if link is not None else serial.Serial(port,baudrate=115200,timeout=4,write_timeout=2,exclusive=True)
        self.covered=covered
        self.expires=0
        self.prev_frame=None
        self.ready=False
        try:
            self.io.reset_input_buffer()
            self.io.write(b'\n')
            self.status=self.hello()
            self.ready=True
            self.off()
        except BaseException:
            self.io.close()
            raise
    def _line(self,msg):
        if not msg.isascii() or '\n' in msg or '\r' in msg:raise ValueError(msg)
        self.io.write((msg+'\n').encode())
        answer=self.io.readline()
        if not answer.endswith(b'\n'):raise InstrumentError('Incomplete USB reply. Check the cable and firmware.')
        result=answer.decode('ascii').strip().split()
        if not result or result[0]=='ERR':raise InstrumentError(' '.join(result) or 'Empty reply')
        return result
    def hello(self):
        row=self._line('HELLO')
        if len(row)!=8 or row[:2]!=['LEAF','1'] or tuple(map(int,row[2:4]))!=(SYS_HZ,ADC_HZ):
            raise InstrumentError('Expected a Leaf v1 at 132 MHz with a 22 MS/s converter')
        return dict(zip(('clock_hz','adc_hz','external_5v','armed','receiver','half_steps'),map(int,row[2:])))
    def _arm(self):
        if not self.covered:raise InstrumentError('Close the guard, then explicitly enable powered operation.')
        if time.monotonic()<self.expires:return
        if self._line('ARM COVERED')!=['OK','ARMED']:raise InstrumentError('Could not arm')
        self.expires=time.monotonic()+44
    def off(self):
        self.expires=0
        if self._line('OFF')!=['OK','OFF']:raise InstrumentError('OFF did not acknowledge. Disconnect power.')
    def close(self):
        try:
            if self.ready:self.off()
        finally:self.io.close()
    def __enter__(self):return self
    def __exit__(self,kind,value,tb):
        try:self.close()
        except Exception:
            if kind is None:raise
    def move(self,n,period=2700):
        if int(n)!=n or n<0 or n>8192 or not (1800<=period<=8000):raise ValueError('Forward motion only, at most 8192 half steps')
        n=int(n)
        while n:
            block=min(n,256)
            self._arm()
            row=self._line(f'MOVE {block} {period}')
            if row[:2]!=['OK','MOVE'] or len(row)!=3:raise InstrumentError('MOVE failed')
            self.status['half_steps']=(self.status['half_steps']+block)&0xffffffff
            if int(row[2])!=self.status['half_steps']:raise InstrumentError('Step counter changed')
            n-=block
    def shot(self,s):
        msg=s.command()
        if s.mode!=NOISE:self._arm()
        row=self._line(msg)
        if len(row)!=8 or row[0]!='DATA':raise InstrumentError('Bad packet header')
        seq,n,first,centre,step,peak=map(int,row[1:7])
        if n!=(s.pre+s.post)*22 or first!=(centre-s.pre)*22 or centre!=256+(2*s.tau if s.mode==ECHO else 0):
            raise InstrumentError('Mismatched sampling window')
        if abs(step*SYS_HZ/2**32-s.hz)>.016 or not (0<=peak<=4095):
            raise InstrumentError('Mismatched clock or detector code')
        if self.prev_frame is not None and seq!=((self.prev_frame+1)&0xffffffff):
            raise InstrumentError('Dropped frame')
        self.prev_frame=seq
        data=self.io.read(n)
        if len(data)!=n or self.io.read(1)!=b'\n' or zlib.crc32(data)!=int(row[7],16):
            raise InstrumentError('Truncated or corrupt frame. Discarded.')
        return Frame(s,seq,first,centre,step,peak,np.frombuffer(data,dtype=np.uint8))

def projection_times(n,fov_mm,g_mTm,gamma=42_577_478.):
    if n<1 or n%2==0 or n>65:raise ValueError('Use an odd sample count from 1 to 65.')
    if not (2<=fov_mm<=80 and .01<abs(g_mTm)<100):raise ValueError('Check field of view and signed gradient values.')
    # k [cycles/m] = gamma [Hz/T] * G [T/m] * t [s].
    return np.rint((np.arange(n)-n//2)*1e12/(gamma*g_mTm*fov_mm)).astype(int)

