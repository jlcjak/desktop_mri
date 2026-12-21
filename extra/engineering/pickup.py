"""Far-field pickup and small-signal injection sensitivity. Assumptions only."""
from pathlib import Path
import math,json
from radio import chain
D=Path(__file__).parent
sim=json.loads((D/'receiver-tests.json').read_text())
meas=sim['tests']['pickup']['obs'][0]['measures']
nu=sim['ac_frequency_Hz']
info=chain(nu)
A=16*math.pi*.0154**2
# Plane wave H = E/Z0, B = E/c. Peak amplitudes, worst orientation.
emf=2*math.pi*nu*A/299792458.
gain=10.**(meas['at_adc']['db']/20.)
boost=10.**(meas['at_coil']['db']/20.)
signal=info['coil_peak_uV_ml']*1.e-6
prop=emf*gain
# Tank reactance times voltage enhancement is an order-of-magnitude Rx
# impedance for the high-Q lumped network. Ignores actual external paths.
Z=2*math.pi*nu*info['L_uH']*1e-6*boost
one_pf=2*math.pi*nu*1e-12*Z
mV=1000
headline=dict(f_Hz=nu,NA_m2=A,air_emf_V_per_Vm=emf,
    peak_1ml_coil_uV=1e6*signal,peak_1ml_ADC_mV=mV*signal*gain,receive_gain_VV=gain,
    mV_m_for_1ml_ideal=signal/emf*mV,mV_m_for_0p75V_adc_peak=.75/prop*mV,
    approx_tank_impedance_ohm=Z,induced_tank_uV_per_10mV_1pF=1e6*.01*one_pf,
    cap_injection_equiv_ml=.01*one_pf/(signal*boost),
    caveat='Single far-field CW and one arbitrary capacitive path at resonance. No field or emissions assumed to exist. Ignore saturation above available ADC range. Near-field magnetic pickup follows a different law. Peak water values assume full recovery.')
for k,v in headline.items():
    if type(v)!=str:print(k,round(float(v),7))
(D/'results'/'pickup.json').write_text(json.dumps(headline,indent=2)+'\n')
