"""Evaluate the optional post-print key on the six rotational degrees of freedom.

No magnet or powered hardware is involved. The saved STEP and STLs are blanks.
Read the fit sheet before using these figures. Mechanical screening only.
"""
from pathlib import Path
from dataclasses import asdict,replace
from concurrent.futures import ThreadPoolExecutor
import csv,json,hashlib
import numpy as np
import subprocess,tempfile,itertools,math
from motion import Case,fields
from routing import trace
from short_leads import shorter
HERE=Path(__file__).resolve().parent
OUT=HERE/'results'
CFG=json.loads((HERE.parent/'design'/'dimensions.json').read_text())
b,c,f=map(CFG.get,('bearing','caddy','frame'))
rkeys=('integration_steps acceleration_rad_s2 insert_pin_N cap_pin_N total_pin_N '
       'insert_rel_deg cap_rel_deg insert_change_deg cap_change_deg worst_insert_stop_deg '
       'worst_cap_stop_deg insert_stick_mNm cap_stick_mNm last_residual_rad_s active_J_micro').split()
# Nominal post-print fit. Pressure, modulus, friction and strength must be checked
# on the actual print. Connection stiffness is an exploration interval only.
z=61.25
def measurements():
    front=b['cap_face']; R=b['cap_od']/2
    measured=1.75; delta=.10
    hole=measured+delta
    allowance=.30
    mouth=b['cap_stop']
    lip=mouth+b['cap_depth']
    stem_tip=c['length']+b['cup_floor']
    # Refer all measurements to the spindle, allowing 0.30 axial placement
    # error and a hole as large as 2.00 in this geometric evaluation only.
    lim=1.+allowance
    clear={
        'lip_land_to_chamfer':z-lim-mouth-.55,
        'lip_land_to_inner_face':lip-z-lim,
        'insert_to_open_end_chamfer':stem_tip-.4-z-lim,
        'barrel_to_front_chamfer':b['rotor_end']-.4-z-lim,
        'grip_hole_tangential':c['bore']/2-1.9-lim,
        'band_back_to_rear_chamfer':z-2.5-mouth-.55,
        'band_edge_to_stand_nominal':z-2.5-f['front_z0'],
        'pusher_to_cross_hole_envelope':lip-z-lim,
        'barrel_axial_with_heel_at_stop':lip-b['rotor_end'],
        'caddy_axial_with_heel_at_stop':lip-stem_tip,
    }
    # Barrel flange to rear stand = 0.6. Largest possible free axial travel
    # comes from gravity, end play and end thrust. The cap should not rub.
    free=(mouth-b['flange_front'])-(f['front_z0']-f['rear_z0'])
    assert min(clear.values())>.15 and abs(free-1.3)<1e-4 and abs(front-z-6.75)<1e-5
    # Worst effective diameter at the nominal key ends and along rotation.
    # No tape tails, pin burrs or filament bends may extend outside this.
    max_r=15.20; runout=.40
    front_keep=19.2-3.4 # inward envelope incl gradient contact tails
    clear['assumed_min_radial_to_header']=front_keep-max_r-runout
    # Both original and shorter wire routings, radius increased from 15.0 to 15.2.
    # The entire axial play interval is included in trace().
    h=json.loads((HERE.parent/'design'/'harness.json').read_text())
    envelopes={};allwire=1e6
    for name,data in [('base',h),('short',shorter())]:
        for row in data:
            p,stats=trace(row,.04)
            g=stats['full_turn_lower_bound_mm']['cap']-(max_r-R)
            envelopes[name+'_'+row['key']]=g
            # Distance to an infinitely long pin line in the service window.
            # Trimming is unnecessary here. 17–23 deg toward the upper left viewed from the cap.
            for angle in np.linspace(17,23,61):
                for sign in (-1,):
                    a=np.deg2rad(angle*sign)
                    side=p[:,0]*np.cos(a)-p[:,1]*np.sin(a)
                    dz=np.maximum(0,np.abs(p[:,2]-z)-.70-.30)
                    dist=np.hypot(side,dz).min()
                    # Include 0.04 mm wire path spacing + angle sample gap
                    # over the full wire radius from the axis, 0.4 mm
                    # radial motion, 0.25 lateral hole offset, 1 mm tool radius.
                    guard=np.hypot(p[:,0],p[:,1]).max()*np.deg2rad(.05)
                    allwire=min(allwire,dist-runout-.25-.02-guard-row['od']/2-1.)
    a=np.deg2rad(23)
    plate=front_keep*np.cos(a)-31.4*np.sin(a)-runout-.25-1.
    # insert and remove below |r|=52, y > -52, so above controller and RF guard
    # except if the builder changes the wire, housing or tool envelope.
    reach={'segment_radius_mm':52,'angle_from_vertical_deg_upper_left':[17,23],
        'pin_to_wires':float(allwire),'pin_to_plate_box':float(plate),
        'pin_to_end_stand':z-.7-.30-1.-f['front_z0']}
    assert min(envelopes.values())>0 and min(clear.values())>0
    assert min(reach[k] for k in ('pin_to_wires','pin_to_plate_box','pin_to_end_stand'))>0,reach
    return dict(units='mm',pin_d_at_nominal=measured,hole_at_nominal=hole,axis_z=z,
        from_face=front-z,axial_float=free,free_radii_mm={
        'insert':(b['rotor_i']-c['od'])/2,'cap':(b['cap_id']-b['rotor_d'])/2},
        clearance=clear,cap_band_to_wires=envelopes,access=reach,
        permitted_outer_radius=max_r,assumed_max_runout=runout,
        service_limits='Straight filament or nonmagnetic pusher only. Fingers, locks, non-stock parts, different wire dressing and deflection remain unverified.')
def scenario(binary,case,test):
    mode,clear,K,dry,damp=test
    mass=.09 if K else 0
    out=subprocess.check_output([binary,*map(str,asdict(case).values()),'-',*map(str,[clear,K,dry,damp,mass])],text=True).splitlines()
    def read(keys,line):
        v=list(map(float,line.split(',')))
        assert len(keys)==len(v) and np.isfinite(v).all()
        return dict(zip(keys,v))
    m=read(fields,out[0]);f=read(rkeys,out[1])
    del m['load_J_micro']
    assert f['last_residual_rad_s']<5e-7
    return dict(mode=mode,hole_over_pin_mm=clear,pin_stiff_N_mm=K,grip_mNm=dry,damping_ratio=damp,**asdict(case),**m,**f)
def quantile(rows,k):return [float(x) for x in np.percentile([r[k] for r in rows],[0,50,95,100])]
def report(rows):
    # All tangential loads assigned to one side. A 5 mm local lever for
    # single shear plus an auxiliary axial 1 g load on the entire insert
    # and cap. These are engineering demands, not allowables or certification.
    force=max(r['total_pin_N'] for r in rows)
    axial=max((r['mass']-.02313)*9.81 for r in rows)
    F=np.hypot(force,axial)
    d=1.70
    values=('acceleration_rad_s2','insert_pin_N','cap_pin_N','total_pin_N',
            'insert_change_deg','cap_change_deg','worst_insert_stop_deg','max_error_deg',
            'worst_cap_stop_deg','peak_lag_rad','insert_stick_mNm','cap_stick_mNm')
    return dict(count=len(rows),summary={k:quantile(rows,k) for k in values},
        rotor_phase_flag=sum(r['peak_lag_rad']>math.pi for r in rows),
        stop_over_1p5_deg=sum(r['worst_insert_stop_deg']>1.5 for r in rows),
        screening_load_case=dict(assumed_axial_N=axial,peak_dynamic_N=force,
        combined_N=F,shear_avg_MPa=F/(np.pi*d*d/4),bending_MPa=32*F*5/(np.pi*d**3),
        barrel_bearing_MPa=F/(d*1.6),minimum_assumed_pin_mm=d))
def run():
    assert __debug__,'Use standard assertions'
    geometry=measurements()
    # Restrict trials to the balanced, lined parameter family used for the demo.
    # Replay identical tolerances across every condition. The other 480 cases
    # remain separately reported in motion.json, including stalled builds.
    with open(OUT/'motion-sensitivity.csv',newline='')as f:
        records=[r for r in csv.DictReader(f)if r['trial']=='balanced_lined']
    assert len(records)==160
    cs=[Case(**{k:type(v)(float(r[k])) for k,v in asdict(Case()).items()}) for r in records]
    modes=[
      ('shim_only',0,0,.40,0),
      ('oversize',.30,30,.02,.2),
      ('loose',.10,30,.02,.2),
      ('fitted',.10,30,.40,.2),
      ('snug',.10,30,1.5,.2),
    ]
    n=Case()
    data=dict(units='SI except where marked',notes=__doc__,measurements=geometry,
        assumptions='Driven at every integration step including take-up. Dry shims and journal, compliant key contact. Grip is maximum resisting torque of fitted insert, cap half this number. Angular play from innermost contact on each. All contacts and loads assumed, no material qualification. The first unkeyed trial is a sensitivity test. It has no positive retention. No creep, dropping or jamming model.',
        ordered_quantiles=['minimum','median','p95','maximum'],tests={},study={})
    with tempfile.TemporaryDirectory()as d:
        binary=Path(d)/'fitted'
        subprocess.run(['c++','-DPOSTFIT','-std=c++17','-Wall','-O3',HERE/'indexer.cpp','-o',binary],check=True)
        checks={
            'nominal':(n,modes[3]),'half_dt':(replace(n,dt_us=10),modes[3]),
            'unrestrained':(n,('zero_grip',0,0,0,0)),
            '4000us':(replace(n,period_us=4000),modes[3]),
            'scan_10':(replace(n,period_us=2700,stops=20),modes[3]),
            'scan_12':(replace(n,period_us=2700,stops=24),modes[3]),
            'loose':(n,modes[2]),'loose_half_dt':(replace(n,dt_us=10),modes[2]),
            'overload':(replace(n,Nm=.021,sliding=.55,axial=2.75,extra_normal=1.7),modes[3])}
        for name,(case,t) in checks.items():
            a=scenario(binary,case,t)
            data['tests'][name]=a
            print(name,a['worst_insert_stop_deg'],a['total_pin_N'],a['max_error_deg'],a['last_residual_rad_s'],flush=True)
        tc=data['tests']
        assert tc['unrestrained']['worst_insert_stop_deg']>10 and tc['overload']['max_error_deg']>180
        assert tc['nominal']['worst_insert_stop_deg']<1.
        for prev,half in [('nominal','half_dt'),('loose','loose_half_dt')]:
            assert abs(tc[prev]['worst_insert_stop_deg']-tc[half]['worst_insert_stop_deg'])<.1
            assert abs(tc[prev]['total_pin_N']-tc[half]['total_pin_N'])<.04
        def submit(item):return scenario(binary,*item)
        rows=[]
        with ThreadPoolExecutor(max_workers=6)as pool:
            for t in modes:
                rr=list(pool.map(submit,[(k,t)for k in cs]))
                rows.extend(rr)
                rep=report(rr)
                data['study'][t[0]]=rep
                print(t[0],rep['stop_over_1p5_deg'],rep['rotor_phase_flag'],rep['summary']['worst_insert_stop_deg'],rep['summary']['total_pin_N'],flush=True)
            # Vary pin stiffness and damping independently on the same 12 builds
            # with the largest calculated impact loads in the loose-fit test.
            rr=[r for r in rows if r['mode']=='loose']
            worst=np.argsort([r['total_pin_N'] for r in rr])[-12:]
            cases=[(cs[i],('contact_range',.10,k,.02,dmp)) for i,k,dmp in itertools.product(worst,[5,30,150],[.08,.2,.4])]
            rr2=list(pool.map(submit,cases))
            rows.extend(rr2)
            data['study']['contact_range']=report(rr2)
            print('contact_range',data['study']['contact_range']['screening_load_case'],flush=True)
    data['hashes']={str(p.relative_to(HERE.parent)):hashlib.sha256(p.read_bytes()).hexdigest()for p in
                    [HERE/f for f in ('retention.py','retention.hpp','indexer.cpp','motion.py','routing.py','short_leads.py')]+
                    [HERE.parent/'design'/'dimensions.json',HERE.parent/'design'/'harness.json',OUT/'motion-sensitivity.csv']}
    with (OUT/'retention-trials.csv').open('w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)
    (OUT/'retention.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':run()
