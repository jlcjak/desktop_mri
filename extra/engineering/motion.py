"""Indexed rotation. Rebuild the 15 s display run and sensitivity study.
The high-rate solver uses 4 angular DOFs plus two current states. Output
coordinates are rad and s, with twenty microsecond baseline integration.
This is engineering screening with assumed parameters, not a measured motor.
"""
from pathlib import Path
from dataclasses import dataclass,asdict,replace
import tempfile,subprocess,csv,json
import numpy as np
from concurrent.futures import ThreadPoolExecutor
HERE=Path(__file__).parent
OUT=HERE/'results'
@dataclass(frozen=True)
class Case:
    gear:float=32*22*26*31/(9*11*9*10)
    command:float=4075.77/64
    Nm:float=.038
    sliding:float=.185
    mass:float=.046
    eccentric:float=.00070
    flat:float=3.28
    gap:float=.30
    gear_half_deg:float=.45
    offx:float=.04
    offy:float=-.085
    stiffness:float=2.2
    axial:float=.055
    extra_normal:float=.17
    inertia:float=.000143
    current_s:float=.00086
    period_us:int=2350
    stops:int=16
    take_up:int=256
    dt_us:int=20
    length_s:float=15.
    start_us:int=12000
    end_us:int=25000
fields='time_s first_loss_deg max_error_deg final_deg peak_lag_rad static_mNm dog_mNm speed_after200 drift_after200_deg gear_mNm flat_mNm peak_rad_s energy_J load_J_micro motion_s'.split()
def test(binary,c,f='-'):
    a=[str(binary),*[str(t) for t in asdict(c).values()],str(f)]
    out=subprocess.check_output(a,text=True)
    stats=dict(zip(fields,map(float,out.strip().split(','))))
    assert len(stats)==len(fields) and np.isfinite(list(stats.values())).all()
    return dict(**asdict(c),**stats)
def run(count=160):
    r=np.random.default_rng(108)
    with tempfile.TemporaryDirectory() as td:
        binary=Path(td)/'drive'
        path=Path(td)/'steps.csv'
        subprocess.run(['c++','-std=c++17','-Wall','-O3',HERE/'indexer.cpp','-o',binary],check=True)
        a=Case()
        baseline=test(binary,a,path)
        arr=np.genfromtxt(path,delimiter=',',names=True)
        keys=arr.dtype.names
        assert np.all(np.diff(arr['time'])>0)
        assert abs(baseline['final_deg']-360)<.18 and abs(baseline['time_s']-15.)<1e-5
        assert arr['half_steps'][-1]==4076 and np.sum(np.diff(arr['on'])<0)==16
        assert np.max(abs(arr['drive']-arr['barrel']))<.085
        assert np.max(abs(arr['shaft']-arr['drive']))<.1
        np.savez_compressed(OUT/'movement.npz',**{k:arr[k] for k in keys})
        np.savetxt(OUT/'movement.csv',np.column_stack([arr[k][::10] for k in keys]),
                   delimiter=',',header=','.join(keys),comments='',fmt='%.7f')
        scenario=dict(nominal=baseline,half_dt=test(binary,replace(a,dt_us=10)),
           no_takeup=test(binary,replace(a,take_up=0)),ratio64=test(binary,replace(a,gear=64)),
           corrected64=test(binary,replace(a,gear=64,command=64)),scan=test(binary,replace(a,period_us=2700,stops=24)),
           weaker=test(binary,replace(a,Nm=.022)),
           interference=test(binary,replace(a,Nm=.021,sliding=.55,axial=2.75,extra_normal=1.7)))
        assert abs(scenario['half_dt']['max_error_deg']-baseline['max_error_deg'])<.08
        for k,t in scenario.items():print(k,*[round(t[n],4) for n in ('final_deg','max_error_deg','peak_lag_rad','dog_mNm','speed_after200')],flush=True)
        # Uniform bands chosen for sensitivity. Offsets limited to cases that can assemble.
        U=r.uniform
        def random_case():
            gap=U(.155,.44)
            az=U(-np.pi,np.pi)
            off=U(0,min(.22,gap*.92))
            g=r.choice([a.gear,64.])
            return Case(gear=g,command=g,Nm=U(.021,.043),sliding=U(.18,.48),
                mass=U(.038,.056),eccentric=U(0,.0023),flat=U(3.08,3.42),
                gap=gap,gear_half_deg=U(.24,1.1),offx=off*np.cos(az),offy=off*np.sin(az),
                stiffness=U(.75,4.3),axial=U(.03,.24),extra_normal=U(.05,.49),
                inertia=U(.000092,.00031),current_s=U(.00052,.0016),
                period_us=int(r.choice([2350,2700,4000])),stops=16)
        with ThreadPoolExecutor(5) as pool:
            samples=[random_case() for _ in range(count)]
            paired={'immediate_release':[replace(p,start_us=0,end_us=0) for p in samples],
                    'phase_hold':samples,
                    'phase_hold_low_drag':[replace(p,sliding=p.sliding*.65) for p in samples],
                    'balanced_lined':[replace(p,sliding=p.sliding*.65,
                                   eccentric=p.eccentric*.00085/.0023) for p in samples]}
            cases=[]
            for name,group in paired.items():
                cases.extend(dict(trial=name,**row) for row in pool.map(lambda p:test(binary,p),group))
        with (OUT/'motion-sensitivity.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(cases[0]));writer.writeheader();writer.writerows(cases)
        scenario['sweep']={}
        for rate in paired:
            rr=[t for t in cases if t['trial']==rate]
            lost=[t for t in rr if t['peak_lag_rad']>np.pi]
            settled=[t for t in rr if t['speed_after200']<.01 and t['drift_after200_deg']<.05]
            q=lambda k:np.percentile([t[k] for t in rr],[0,50,95,100]).tolist()
            scenario['sweep'][rate]=dict(total=len(rr),flagged_phase=len(lost),settled=len(settled),
                  over_1p5_deg=sum(t['max_error_deg']>1.5 for t in rr),
                  max_error_deg_min_med_95_max=q('max_error_deg'),dog_mNm_min_med_95_max=q('dog_mNm'),
                  steady_required_mNm_min_med_95_max=q('static_mNm'))
        (OUT/'motion.json').write_text(json.dumps(scenario,indent=2)+'\n')
        print(scenario['sweep'])
if __name__=='__main__':run()
