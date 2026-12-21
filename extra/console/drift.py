"""Centre-frequency monitor for a phase-cycled, zero-gradient spin echo.

Use only after empty-vs-water, repeatability and pulse tests. The estimates
are sensitive to room RF and rotation of an asymmetric specimen. A stable
tone does not demonstrate MR. Monitoring never requires an extra RF shot.
"""
import numpy as np
from instrument import InstrumentError,ECHO

SPAN=80.
GAP=96.  # separation of two disjoint windows in us
MIN_PAIRS=4
MAX_STEP=850
MAX_TRAVEL=5000
def quadratures(f,offset=0):
    """I/Q before and after the echo; never use a gradient-encoded trace."""
    if f.shot.mode!=ECHO or f.shot.t or f.shot.a:
        raise ValueError('Only a zero-gradient echo can be a frequency reference')
    if abs(offset)>25:raise ValueError('Reference offset exceeds 25 us')
    if f.clipped>.002:raise ValueError('Clipped reference')
    return np.array([f.demod(SPAN,offset-sign*GAP/2) for sign in (1,-1)])
def estimate(q):
    """q has axes pair, excitation phase 0/2, early/late.

    Phase increases with positive frequency in Frame.demod(). The phase
    difference is periodic in 1/GAP, so a separate sweep is mandatory first.
    """
    q=np.asarray(q,complex)
    if q.ndim!=3 or q.shape[1:]!=(2,2) or not np.isfinite(q).all():
        raise ValueError('Bad pair data')
    n=len(q)
    if n<MIN_PAIRS:raise ValueError('Tracking needs at least four pairs per reference')
    diff=.5*(q[:,0]-q[:,1])
    common=.5*(q[:,0]+q[:,1])
    v=diff.mean(axis=0)
    conv=1e6/(2*np.pi*GAP)
    rot=v[1]*v[0].conjugate()
    hz=float(np.angle(rot)*conv)
    amplitude=abs(v)
    # Use a complex SEM, not just quadrature noise. Includes pair variations.
    floor=np.maximum(diff.std(axis=0,ddof=1)/np.sqrt(n),1e-8)
    ratio=float(np.min(amplitude/floor))
    pickup=float(np.max(abs(common.mean(axis=0))/np.maximum(amplitude,1e-8)))
    # Circular, leave-one-pair-out standard error propagates phase differences
    # without imposing an equal early/late amplitude.
    jack=(n*v-diff)/(n-1)
    j=jack[:,1]*jack[:,0].conjugate()
    error=float(conv*np.sqrt((n-1)/n*np.sum(np.angle(j*rot.conjugate())**2)))
    why='ok'
    if np.min(amplitude)<.01 or ratio<2.8:why='weak reference'
    elif pickup>1.3:why='strong common pickup'
    elif max(amplitude)>2.35*min(amplitude):why='asymmetric echo'
    elif error>680:why='uncertain phase'
    elif abs(hz)>2700:why='outside tracking band'
    return dict(residual_Hz=round(hz,4),phase_SE_Hz=round(error,4),
            min_complex_SNR=round(ratio,4),max_pickup_ratio=round(pickup,4),quality=why)
class Tracker:
    def __init__(self,hz,enabled=False):
        self.base=self.hz=int(hz)
        self.enabled=enabled; self.bad=0
        self.last=-1;self.warning=None;self.history=[]
    def record(self,angle,q,last=False):
        if self.warning is not None:raise InstrumentError(self.warning)
        if angle!=self.last+1:raise ValueError('One centre reference is required at the start of each view')
        m=estimate(q)
        self.last=angle
        before=self.hz
        if m['quality']=='ok':
            self.bad=0
        else:self.bad+=1
        if self.enabled and not last:
            if self.bad>=3 or m['quality']=='outside tracking band':
                self.warning='Tracking lost. Stop and repeat the blank, frequency sweep and pulse check.'
            elif not self.bad:
                # A dead band limits hunting on weak or freshly tuned data.
                target=m['residual_Hz']
                if abs(target)>max(180.,m['phase_SE_Hz']*.85):
                    step=int(np.clip(round(.62*target),-MAX_STEP,MAX_STEP))
                    nexthz=self.hz+step
                    if abs(nexthz-self.base)>MAX_TRAVEL or not 1_100_000<=nexthz<=2_000_000:
                        self.warning='Tracking limit reached. Recheck temperature and tuning.'
                    else:self.hz=nexthz
        row=dict(view=angle,used_Hz=before,**m,next_Hz=self.hz,stop=self.warning or '')
        self.history.append(row)
        return row
