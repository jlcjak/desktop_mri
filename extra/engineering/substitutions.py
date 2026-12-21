"""Dry comparison of two retail alternatives. Does not change the design."""
from pathlib import Path
import numpy as np, json, hashlib
from tie_stack import trial, margin, sections,lead_clearance,items
from fit import stack
from magnet import GAMMA,BR,cubes
from radio import chain
D=Path(__file__).parent
n=sum(x[1] for x in sections())
summary=dict(assumption='Dry screening of 200 mm CAD ties and 205 mm shop cut. Washer variation assumed +/-0.05 mm. Liner is an exact layer. Other assumptions match tie_stack.py and fit.py. Reference CAD fixed.',
             washer_trials=[],journal_trials=[],field=[])
solids=json.loads((D/'data/assembly.json').read_text())['bodies']
def ends(length):
    # Check extra length beyond the 200 mm reference against axis-aligned
    # boxes of *all* other installed solids. The first 200 mm is unchanged.
    gaps=[]
    for j in range(1,5):
        x,y,z=items['STUD'+str(j)]['cad'][3::4]
        for side in (-1,1):
            tip=x+100+100*side
            ext=tip+side*(length-200.)*.5
            lo=np.array([min(tip,ext),y-2,z-2])
            hi=np.array([max(tip,ext),y+2,z+2])
            distances=sorted((np.linalg.norm(np.maximum(0,np.maximum(lo-body['hi'],body['lo']-hi))),i,body['name'])for i,body in enumerate(solids))
            assert distances[0][0]==0 and distances[0][2].startswith('Brass stud')
            assert distances[1][0]>0
            gaps.append(dict(stud=j,end=side,nearest=distances[1][2],clearance_mm=round(float(distances[1][0]),4)))
    return gaps
summary['long_stock']={'stock_mm':250,'finish_mm':205,'max_envelope_test_mm':206,
                       'gap_to_new_cable_route_at_max_mm':lead_clearance(206),
                       'gap_to_old_cable_route_at_max_mm':lead_clearance(206,'paths'),
                       'box_checks_at_max':ends(206)}
for L in [200,205]:
    for w in [.5,.8]:
        case=dict(rod_mm=L,washer_mm=w,tip_mm=round(margin(L,n,w,w,3.2,3.2)/2,3),
                  lead_clearance_mm=lead_clearance(L))
        for status in ('raw','calibrated'):
            test=trial(fitted=(status=='calibrated'),stock=L,washer_mm=w)
            case[status]={k:test[k]for k in ('trials','insufficient_full_nut_height','under_one_full_pitch','under_pitch_with_measurement_guard')}
        print(L,w,case['tip_mm'],case['raw']['under_pitch_with_measurement_guard'],case['calibrated']['under_pitch_with_measurement_guard'])
        summary['washer_trials'].append(case)
for liner in [.08,.09,.10]:
    case=dict(film_mm=liner,nominal_gap_mm=round(.9-2*liner,2))
    for status in ('raw','calibrated'):
        r=stack(calibrated=(status=='calibrated'),liner_mm=liner)
        case[status]=r['journal_effective_radius']
    print(liner,case['raw']['fail'],case['calibrated']['fail'])
    summary['journal_trials'].append(case)
B0=float(np.linalg.norm(cubes(np.array([[0.,0.,0.]]))))
force=json.loads((D/'results'/'magnetic-loads.json').read_text())
forces=np.array(force[str(max(int(x)for x in force if x.isnumeric()))]['full_ring_N'])
sep=abs(forces[:2,2].sum())
for br in [BR,1.29,1.32]:
    m=B0*br/BR;p=chain(m*GAMMA)
    entry=dict(Br_T=br,centre_mT=m*1000,f0_Hz=m*GAMMA,mid_section_force_N=sep*(br/BR)**2,illustrative_tank_V=p['tx_tank_V_peak'],idealised_pulse_us=p['t90_us'])
    summary['field'].append(entry);print(entry)
assert summary['washer_trials'][1]['tip_mm']<.7
assert summary['washer_trials'][-1]['raw']['under_pitch_with_measurement_guard']==0
assert abs(summary['field'][0]['mid_section_force_N']-12.86)<.1
summary['hashes']={str(p.relative_to(D)):hashlib.sha256(p.read_bytes()).hexdigest()for p in (D/'substitutions.py',D/'tie_stack.py',D/'fit.py',D/'radio.py',D/'results'/'magnetic-loads.json',D/'results/paths-short.json',D/'data/assembly.json')}
(D/'results'/'substitutions.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
