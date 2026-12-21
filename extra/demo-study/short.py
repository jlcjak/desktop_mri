"""Simulate the existing coarse volume preset as a shorter alternative."""
from study import *
from echo import interpolate_z
from presets import PRESETS
p=PRESETS['volume']
def volume(k):
    return interpolate_z(reconstruct(k,p.grid,p.tau,n=61,window=p.window),61).real
def short(l):
    echo.specimen=sample
    for name in ['raspberry','olive','solid']:
        k,k1,m=echo.simulate(l,name,p.grid,p.tau,p.pairs,p.tr,41,p.span,True,.26,626)
        np.savez_compressed(D/(name+'-coarse.npz'),pack=k,sampled=k1,meta=json.dumps(m))
        print(name,m['min_minutes'])
if __name__=='__main__': short(echo.Laboratory())
