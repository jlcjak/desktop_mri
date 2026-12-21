"""Offline screening only. No PCB, firmware, CAD, order or bench settings are changed."""
from evaluate import *
import echo,radio
from scipy.special import ellipk,ellipe
from dataclasses import replace
from scipy.ndimage import map_coordinates
base=Path(__file__).parent
def case(d,n,f):
    p=24/(n-1)
    L=radio.selfL(turns=n,dmm=d,pmm=p)+.25e-6
    factor=radio.sensitivity(turns=n,dmm=d,pmm=p)/radio.sensitivity()
    z=radio.chain(f,L=L,wireR=.28*n*d/(16*30.8))
    for k in ('coil_peak_uV_ml','adc_mVpeak_ml','snr_ml_50us'):z[k]*=factor
    z['t90_us']/=factor
    return z

def profile(x,n):
    a=.0154
    x=x*.001
    r=np.hypot(*x[:,:2].T)[:,None]
    z=x[:,2:3]-.024/(n-1)*(np.arange(n)-(n-1)/2)
    s=(a+r)**2+z**2
    p=4*a*r/s
    K,E=ellipk(p),ellipe(p)
    u=2e-7/np.sqrt(s)
    Bz=(u*(K+(a*a-r*r-z*z)*E/((a-r)**2+z*z))).sum(1)
    Br=(u*z/np.maximum(r,1e-14)*(-K+(a*a+r*r+z*z)*E/((a-r)**2+z*z))).sum(1)
    By=Br*x[:,1]/np.maximum(r[:,0],1e-12)
    return (Bz+1j*By)/radio.sensitivity(turns=n,pmm=24/(n-1))

def sweep():
    import csv
    with open(base/'coil-screen.csv','w') as stream:
        writer=csv.writer(stream)
        writer.writerow(['centreline_mm','turns','target_Hz','model_snr_per_ml_50us','ideal_bank_pF','detuning_Hz','modeled_t90_us'])
        for d,n in [(30.8,16),(28,16),(26,16),(30.8,17),(30.8,18),(30.8,19),(30.8,20)]:
            for f in (1536509,1550000,1630000,1690000):
                c=case(d,n,f)
                writer.writerow([d,n,f,c['snr_ml_50us'],c['C_pF'],c['tuned']-f,c['t90_us']])
if __name__=='__main__':
    sweep()
    g=Grid(angles=16,radial=13,axial=15,fov=20)
    l=echo.Laboratory()
    points=np.indices(l.shape).reshape(3,-1).T+l.low
    assert np.allclose(l.b1,profile(points,16).reshape(l.shape))
    for n in (16,18):
        l.b1=profile(points,n).reshape(l.shape)
        echo.chain=lambda f:case(30.8,n,f)
        width=round(echo.chain(l.centres[1])['t90_us'])
        k,k1,m=echo.simulate(l,'leaf',g,1800,6,.75,width,170,True,.25,626)
        print(n,width,m['central_SNR_median'])
        if n==16:assert np.allclose(k1,np.load(base/'night.npz')['sampled'])
        else:np.savez_compressed(base/'test18.npz',pack=k,sampled=k1,meta=json.dumps(m),turns=n)
