"""Lot sensitivity for the graded 10 mm alternative. Estimates only.

The same three dimensions and polarization are used for every cube in each
case. Real magnets can vary independently. See environment.json and sorting.json
for separate estimates of placement, angle and within-lot variation. Load values
describe restrained trays in the fitted positions only. They are NOT limits on
forces during handling. There is NO bench or USB access.
"""
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
import magpylib as mag
import hashlib, json,sys
from magnet import GAMMA,BR,geometry,probes
from loads import forces,summarize
from paired_frame import paired
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'console'))
from trim import choose
out=here/'results'
SHA=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()

def case(edge,br,force,cmat):
    p,angles,_=geometry()
    q=np.vstack((np.zeros((1,3)),probes(8,8),[[0,0,z] for z in p[::16,2]]))
    n=len(q)
    b=mag.func.cuboid_field('B',observers=np.tile(q,(len(p),1)),dimensions=(edge,)*3,
        polarizations=(br,0,0),positions=np.repeat(p,n,axis=0),
        orientations=Rotation.from_euler('z',np.repeat(angles,n)[:,None])).reshape(-1,n,3)
    whole=np.linalg.norm(b.sum(0),axis=-1)
    f0=float(whole[0]*GAMMA)
    gradient=float(np.ptp(whole[1:-4])*GAMMA)
    trays=b.reshape(4,16,n,3).sum(1)
    isolated=np.array([v[-4+i,0] for i,v in enumerate(trays)])*1000
    partial=np.cumsum(trays[:,0,0])*1000
    assert np.isclose(partial[-1],1000*whole[0])
    # Force is bilinear in the two polarizations at fixed dimensions.
    scale=(br/BR)**2
    loads=[float(np.linalg.norm(j)*scale)for j in force['interface_N']]
    sep=max(loads)
    f=[paired(c,s,pull,hot,separation_N=sep)for c in cmat for s in ('preloaded','slipping','no_slip')
        for pull in (0.,1.,sep)for hot in (False,True)]
    j0=choose(f0)
    return dict(edge_mm=edge,br_T=br,field_mT=whole[0]*1000,proton_Hz=f0,
            matched_16mm_cylinder_span_Hz=gradient,isolated_mT=isolated.tolist(),cumulative_mT=partial.tolist(),
            nominal_full_width_pocket_gap_mm=10.5-edge,interfaces_N=loads,highest_interface_N=sep,
            max_in_place_cube_N=force['max_cube_N']*scale,max_in_place_cube_Nmm=force['max_cube_Nmm']*scale,
            support_load_cases=len(f),max_bearing_mismatch_mm=max(t['mismatch_radial_mm']for t in f),
            max_additional_tie_N=max(t['rod_extra_N']for t in f),max_force_residual_N=max(t['force_balance']for t in f),
            closest_ideal_C_pF=j0[0][1],closest_ideal_rows=j0[0][2],estimated_peak_Hz=j0[0][3])
def sweep(data):
    # Evaluate whether a near setting exists after *measuring* L and C.
    # This is not a recommendation to scan a whole band with a powered coil.
    f0=np.array([i['proton_Hz']for i in data])
    target=np.linspace(min(f0),max(f0),301)
    losses=[];worst=None
    for L in np.linspace(5.7,6.8,12):
        for Cp in np.linspace(25,75,11):
            for tol in [-.05,0,.05]:
                C=(np.array([j[1] for j in choose(1.61e6,L,Cp)]))*(1+tol)+Cp
                peaks=1e9/(2*np.pi*np.sqrt(L*C))
                peaks=peaks[(peaks>=1100000)&(peaks<=2000000)]
                errs=(abs(peaks[None,:]-target[:,None])/target[:,None]).min(1)
                i=np.argmax(errs)
                if worst is None or errs[i]>worst['fraction']:
                    worst=dict(fraction=errs[i],target_Hz=target[i],inductance_uH=L,stray_pF=Cp,tolerance=tol)
                losses.extend(errs.tolist())
    return dict(conditions='301 field frequencies across graded range, 5.7 to 6.8 uH, 25 to 75 pF, capacitances at -5%, nominal or +5% together. Assumes effective L and capacitors known. No driver, noise, parasitic or loading effects.',
        cases=len(losses),worst=worst,count_beyond_2p5_pct=int(np.count_nonzero(np.array(losses)>.025)))
def run():
    cmat=[np.array(d['compliance']) for d in json.loads((out/'paired-frame.json').read_text()).values()]
    data=[];control=None
    for edge in [9.9,10.,10.1]:
        force=summarize(*forces(m=5,edge_mm=edge))
        if edge==10:
            old=json.loads((out/'magnetic-loads.json').read_text())['5']
            assert np.allclose(force['interface_N'],old['interface_N'],atol=1.e-6)
            control=case(edge,BR,force,cmat)
            assert abs(control['proton_Hz']-1536509)<1
        for br in [1.29,1.305,1.32]:
            d=case(edge,br,force,cmat)
            data.append(d)
            print(edge,br,*(round(d[k],5)for k in ('field_mT','proton_Hz','highest_interface_N','max_bearing_mismatch_mm','closest_ideal_C_pF')))
    sensitivity=sweep(data)
    print(sensitivity)
    record=dict(scope=__doc__,source='https://www.supermagnete.de/eng/data_sheet_W-10-N.pdf',
        assumptions='Pocket centres fixed. Uniform equal cubes. Finite cuboids, 5 by 5 by 5 cells per load integration. Full separation load applied conservatively at both stands plus an extra one-sided perturbation up to the same load. Existing compliance matrices. Nominal 6.18056 uH and 40 pF stray for tuning.',
        reference=control,graded=data,tuning_sweep=sensitivity,
        sha256={str(k.relative_to(here.parents[1])):SHA(k) for k in (here/'grade.py',here/'magnet.py',here/'loads.py',here/'paired_frame.py',here.parent/'console/trim.py',out/'paired-frame.json',out/'magnetic-loads.json')})
    (out/'grade.json').write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':run()
