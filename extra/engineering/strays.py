"""Field error budget for a stationary magnet and a rotating specimen.

Uniform polarization assumption. Positions in mm, field in T, reported
frequency units Hz. Permanent magnet and high-mu sphere are *alternative*
motor sensitivity cases, not a model of internal steel and rotor poles.
A bench survey with motor and fasteners fitted is essential.
"""
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
import magpylib as mag
import json
from magnet import geometry,cubes,probes,dipoles,perturbations,GAMMA,BR
OUT=Path(__file__).parent/'results'
TAU=2*np.pi
P,A,POL=geometry()
CENTRE=np.zeros((1,3))
F0=np.linalg.norm(cubes(CENTRE)[0])*GAMMA
TEMP_COEFF=-.0012
TRAY_EXPANSION=70.e-6
seed=4450

def sources(obs,p=P,angles=A,br=BR):
    n=len(obs)
    t=mag.func.cuboid_field('B',observers=np.tile(obs,(len(p),1)),dimensions=(10,10,10),
        polarizations=(br,0,0),positions=np.repeat(p,n,axis=0),
        orientations=Rotation.from_euler('z',np.repeat(angles,n)[:,None]))
    return t.reshape(len(p),n,3)

def stats(x):
    return {f'p{int(a)}':round(float(v),3) for a,v in zip([5,50,90,95,99],
              np.percentile(x,[5,50,90,95,99]))}

def pack(radius,half,n,sigmas):
    pts=np.vstack([CENTRE,probes(radius,half)])
    finite=sources(pts)
    B=finite.sum(0)
    # First-order perturbations about a finite cube reference.
    bias=B-dipoles(P,POL,pts)
    f=np.array([np.linalg.norm(bias+dipoles(p,pol,pts),axis=1)*GAMMA
          for p,pol in perturbations(count=n,seed=seed,sigmas=sigmas)])
    ideal=np.linalg.norm(B,axis=1)*GAMMA
    k=np.linalg.lstsq(pts,(f-f.mean(1,keepdims=True)).T,rcond=None)[0].T
    residual=f-k@pts.T
    changes=np.linalg.norm(B[None,...]-2.*finite,axis=2)*GAMMA
    span=np.ptp(changes,axis=1)
    return dict(observers=len(pts),
        radial_mm=radius,half_length_mm=half,nominal_pp_Hz=np.ptp(ideal),
        nominal_pp_ppm=np.ptp(ideal)*1e6/F0,
        perturbed_pp_Hz=stats(np.ptp(f,axis=1)),
        residual_pp_Hz_after_plane_subtraction=stats(np.ptp(residual,axis=1)),
        signed_centre_difference_Hz=stats(f[:,0]-ideal[0]),
        slope_norm_mT_m=stats(np.linalg.norm(k,axis=1)*1e6/GAMMA),
        flipped_one_cube_pp_Hz=[min(span),np.median(span),max(span)],
        flipped_one_cube_worst_pocket=int(np.argmax(span)+1))

def temp():
    # Bound how much the frequency could change under uniform temperature.
    t=np.array([-5.,-1.,-.1,0.,.1,1.,5.])
    br=BR*(1.+TEMP_COEFF*t)
    f1=F0*(1.+TEMP_COEFF*t)
    f2=np.array([np.linalg.norm(sources(CENTRE,P*(1+d*TRAY_EXPANSION),A,m).sum(0))*GAMMA
                 for d,m in zip(t,br)])
    # Opposite axial ends of the stack one degree apart (mean unchanged).
    pts=probes(8,8)
    base=sources(pts)
    gradient=(P[:,2]/np.ptp(P[:,2]))[:,None,None]
    field0=np.linalg.norm(base.sum(0),axis=1)
    field1=np.linalg.norm((base*(1+TEMP_COEFF*gradient)).sum(0),axis=1)
    return dict(reference='Arnold N38UH, reversible induction coefficient as a scenario. Cube grade unknown.',
                dBr_fraction_per_K=TEMP_COEFF,
                assumed_fitted_expansion_per_K=TRAY_EXPANSION,
                temperature_offset_K=t.tolist(),
                induction_shift_Hz=(f1-F0).tolist(),
                incl_tray_scale_shift_Hz=(f2-F0).tolist(),
                end_to_end_one_K_additional_pp_Hz=float(GAMMA*np.ptp(field1-field0)))

def motor():
    # Scalar permeability sphere solution in the uniform background at its centre.
    # This is an upper-polarizability sphere for that chosen radius only.
    centre=np.array([0.,-8.,-143.3])
    ext=cubes(centre[None,:])[0]
    R=.013
    induced=1.e7*R**3*ext
    pt=np.vstack([CENTRE,probes(8,8)])
    ref=cubes(pt)
    def influence(m):
        v=(pt-centre)*.001
        rr=np.linalg.norm(v,axis=1)
        db=1e-7*(3*(v@m)[:,None]*v/(rr[:,None]**5)-m/(rr[:,None]**3))
        return (np.linalg.norm(ref+db,axis=1)-np.linalg.norm(ref,axis=1))*GAMMA
    induced_Hz=influence(induced)
    a=np.linspace(0,TAU,97)
    directions=np.stack([np.cos(a),np.sin(a),np.zeros_like(a)],1)
    cases={}
    for m in [.002,.02,.1]:
        fields=np.array([influence(m*u) for u in directions])
        cases[str(m)]=dict(centre_variation_over_angle_Hz=np.ptp(fields[:,0]),
               extra_spatial_span_worst_Hz=max(np.ptp(fields,axis=1)))
    return dict(centre_mm=centre.tolist(),ambient_mT=(1000*ext).tolist(),
        assumed_induced_moment_Am2=induced.tolist(),
        sphere_centre_shift_Hz=induced_Hz[0],
        sphere_extra_spatial_pp_Hz=np.ptp(induced_Hz),
        rotating_transverse_moment_sweep_Am2=cases)

def surroundings():
    # Selected rays from isocentre, only beyond the trays. Not an exclusion-zone calculation.
    out={}
    radii=np.array([80,100,150,200,250,350,500,700])
    phi=np.arange(128)*TAU/128
    axes=np.stack([np.cos(phi),np.sin(phi),0.*phi],1)
    for r in radii:
        side=cubes(r*axes)
        ax=cubes(np.array([[0,0,r]]))
        out[str(r)]={'radial_plane_peak_mT':float(np.linalg.norm(side,axis=1).max()*1000),
                     'on_axis_mT':float(np.linalg.norm(ax)*1000)}
    return out

if __name__=='__main__':
    runs=300
    cases={
     'illustrative_selected':(.005,.5,.1,.07,.07),
     'ordinary_mixed':(.01,1.,.15,.13,.15),
     'wide_spread':(.035,2.,.20,.2,.3)
    }
    out={'centrefrequency_Hz':float(F0),'Br_T':BR,'packs_per_case':runs,'seed':seed,
        'variables':['relative strength','axis SD per component deg','centre SD per component mm','tray axial SD mm','tray rotation SD deg'],
        'cases':{},'packs':{},
        'parallel_50uT_offset_Hz':GAMMA*50e-6,
        'thermal':temp(),'motor':motor(),'sampled_fringe_field_mm':surroundings(),
        'caveats':['Forward sensitivity study. All distributions and moments assumed.',
           'Unclipped normal deviations are sensitivity scenarios, not simulated quality control.',
           'Finite ideal field plus dipolar tolerance deltas. One reversed cube uses full cuboids.',
           'Plane subtraction is a mathematical diagnostic, not implemented static shimming.',
           'Exterior values ignore nearby magnetic objects and individual magnet handling. They do not define safe access.']}
    for name,sigmas in cases.items():
        out['cases'][name]=sigmas
        out['packs'][name]=[pack(r,h,runs,sigmas)for r,h in [(5,5),(8,8),(10,10)]]
        for x in out['packs'][name]:print(name,x['radial_mm'],round(x['nominal_pp_Hz']),x['perturbed_pp_Hz'],flush=True)
    (OUT/'environment.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(out['thermal'],out['motor'])
