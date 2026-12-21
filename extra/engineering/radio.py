"""Solenoid and spin-echo screening model for water at 293 K. SI except dimensions marked mm.
No promises of imaging. No driver device model. The series source, loss and stray
capacitances below are boundary conditions to sweep when the prototype exists.
"""
import numpy as np
from scipy.special import ellipk,ellipe
from itertools import product
from magnet import GAMMA,BR,cubes
mu=4e-7*np.pi
kB=1.380649e-23
nH=2*997*6.02214076e23/.0180153
hbar=1.054571817e-34
K=293.
C=np.array([47.,100.,220.,470.,1000.,1000.])
def selfL(turns=16,dmm=30.8,pmm=1.6,wire=.8):
    # separated thin-wire loops. Round-wire high-frequency self term.
    r=dmm*.0005
    k=np.arange(1,turns)
    m=4*r*r/(4*r*r+(k*pmm*.001)**2)
    M=mu*r*((2-m)*ellipk(m)-2*ellipe(m))/np.sqrt(m)
    return mu*r*turns*(np.log(8*r/(wire*.0005))-2)+2*((turns-k)*M).sum()
def sensitivity(z=0,turns=16,dmm=30.8,pmm=1.6):
    r=dmm*.0005
    offsets=(np.asarray(z)[...,None]-(np.arange(turns)-(turns-1)/2)*pmm)*.001
    return .5*mu*np.sum(r*r/(r*r+offsets**2)**1.5,axis=-1)
def capbank(f,L,Cp):
    bits=np.array(list(product([0,1],repeat=6)))
    options=(1000+bits@C)*1.e-12
    fs=1./(2*np.pi*np.sqrt(L*(Cp+options)))
    k=np.argmin(abs(fs-f))
    return options[k],int(bits[k]@(1<<np.arange(6))),fs[k]
def signal(B,volml=1,temperature=K):
    # Peak voltage induced at the solenoid before tuning for 90 deg on-resonance, uniform B1.
    m0=nH*(GAMMA*2*np.pi*hbar)**2*B/(4*kB*temperature)
    return 2*np.pi*GAMMA*B*m0*sensitivity()*volml*1.e-6
def receive(f):
    # Approximate closed-loop analysis. Feedback network & AC coupling are the fitted values.
    w=2j*np.pi*f
    beta=1/(1+(1500/(1+1500*w*22e-12))/(100+1/(w*4.7e-9)))
    # ideal closed loop. Check actual gain, group delay, stability and gain compression on the bench.
    h=1/beta
    inter=3300/(3300+1/(w*220e-12))
    out=1/(1+w*47*470e-12)
    return h**3*inter**2*out
def chain(f,L=None,Cp=40e-12,wireR=.28,sourceR=1.2,drive=5.,rxsource=.6):
    # C0G switches, 47k/2k2 detector, 1k+1k limiter, C37 into 10k bias.
    L=selfL()+.25e-6 if L is None else L
    c,j,f0=capbank(f,L,Cp)
    w=2j*np.pi*f
    cap=w*(c+Cp)
    txshunt=1/(cap+1/49200+1/2000)
    # First harmonic of a 50% duty square wave. Assumes limiter fully conducting on TX.
    i=2/np.pi*drive/abs(2.2+wireR+sourceR+w*L+txshunt)
    tank=i*abs(txshunt)
    rload=1/49200+1/(2000+1/(w*330e-12)+10000)
    rxshunt=1/(cap+rload)
    z=rxsource+wireR+2.2+w*L
    Q=abs(rxshunt/(z+rxshunt))
    factor=abs(10000/(10000+2000+1/(w*330e-12)))
    rpar=1/(1/10000+1/(2000+1/(w*330e-12)+1/(1/z+cap+1/49200)))
    # Input noise of OPA356 and passive network. 100 ohm feedback leg referred to input.
    ne=np.sqrt(4*kB*K*(rpar.real+100)+5.8e-9**2)
    gain=abs(receive(f))
    step=1.6575/256
    noiseq=step/np.sqrt(12*11e6)
    nadc=np.hypot(ne*gain,noiseq)
    peak=signal(f/GAMMA)*Q*factor*gain
    # Rotating component of linear B1 is half the sinusoidal peak field.
    t90=.5/(GAMMA*sensitivity()*i)
    return dict(freq=f,L_uH=L*1e6,C_pF=c*1e12,links=j,tuned=f0,b1_uT_A=sensitivity()*1e6,
        tx_A_peak=i,tx_tank_V_peak=tank,t90_us=t90*1e6,rx_enhancement=Q,coil_peak_uV_ml=signal(f/GAMMA)*1e6,
        passive_factor=factor,voltage_gain=gain,noise_nV_sqrtHz=ne*1e9,adc_mVpeak_ml=peak*1000,
        adc_rms_mV_50us=nadc*1000/np.sqrt(50e-6),snr_ml_50us=peak*np.sqrt(50e-6)/nadc,
        equivalent_at_echo_us=Q/(np.pi*f)*1e6)
if __name__=='__main__':
    B0=cubes(np.zeros((1,3)))[0,0]
    f=GAMMA*B0
    print('RF screening estimate, approximate conditions without interference')
    for k,v in chain(f).items():print(k,round(v,5))
    print("B1 along bore [mm, relative]",list(zip(range(0,13,2),np.round(sensitivity(np.arange(0,13,2))/sensitivity(),3).tolist())))
    scenarios=np.array([[p[k] for k in ['tx_A_peak','tx_tank_V_peak','t90_us','rx_enhancement','snr_ml_50us']] for p in (chain(GAMMA*B0*b/BR,L=selfL(dmm=d,pmm=p)+l*1e-6,sourceR=sr,wireR=r,Cp=c*1e-12,drive=v,rxsource=rr) for b,d,p,l,sr,r,c,v,rr in product([1.13,1.24,1.42],[30.5,31.1],[1.55,1.65],[.15,.5],[.4,2.4],[.18,.52],[25,70],[4.5,5.25],[.38,1.2]))])
    print("Sensitivity envelope across",len(scenarios),"boundary combinations. Columns A, V, us, V/V, SNR/ml")
    print(np.round([scenarios.min(0),scenarios.max(0)],3))

