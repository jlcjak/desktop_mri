"""Parametric clearance and assembly tolerance study, millimetres.
Negative gaps mean interference. The process distributions are design experiments,
not measured printer statistics. All XY size terms are diametral unless labelled.
"""
from pathlib import Path
import numpy as np
from itertools import combinations
from shapely.geometry import Point,box
from shapely.affinity import rotate,translate
import json
from magnet import geometry
HERE=Path(__file__).parent
D=json.loads((HERE.parent/'design'/'dimensions.json').read_text())
OUT=HERE/'results'
def static():
    rods=[Point(x,y).buffer(4.65/2,quad_segs=128) for x,y in D['frame']['rod_holes']]
    ho=Point(0,0).buffer(39,quad_segs=256)
    cube,phi,_=geometry()
    edge=Point(0,0).buffer(70,quad_segs=256).boundary
    gap={}
    for j,key in [(0,'outer'),(16,'inner')]:
        holes=[]
        for i in range(j,j+16):
            p=rotate(box(-5.25,-5.25,5.25,5.25),phi[i],use_radians=True)
            holes.append(translate(p,*cube[i,:2]))
        m=lambda a,b:round(min(x.distance(y) for x in a for y in b),4)
        gap[key]=dict(pocket_to_opening=m(holes,[ho]),pocket_to_edge=m(holes,[edge]),
              pocket_to_rod=m(holes,rods),pocket_to_pocket=round(min(x.distance(y) for x,y in combinations(holes,2)),4))
    # Every journal angle. Off-centred barrel driven by gravity, from the two
    # actual rim geometry envelopes. Slots & pockets are worst-case solid disks.
    t=np.linspace(0,2*np.pi,1441)
    x=.11*np.sin(t);y=-.325+.06*np.cos(t)
    gap['rotation']=dict(ray_samples=len(t),former_radial=float((13.1-11.8-np.hypot(x,y)).min()),
         plate_to_flange=float((19.2-16-np.abs(x)).min()),left_to_plate_header=19.2-3.4-15-.11,
         cap_to_RF_pair=18.95-1.6-15-.4,plate_corner_to_bore=39-np.hypot(21.15,31.4),
         rib_to_magnet=np.hypot(55,46.5)-70,collar_to_rotor=.9,shaft_end_to_socket_floor=1.4,
         pin_to_hole_floor=1.4,engaged_pin=5.,motor_boss_to_coupler=2.3,
         bearing_diametral_with_liner=24.5-23.6-.16,carrier_caddy_clearance=20.4-19.5-.20,
         coil_axial_float=98.2+4.4-102.2,spinning_axial_float=115.5-114.2,centre_plate_wire_gap=19.2-15.8)
    for row in gap.values():assert min(row.values())>0
    return gap
def q(v,threshold=0.):
    return {'min_p01_p50_p99_max_mm':np.round(np.percentile(v,[0,1,50,99,100]),5).tolist(),
        'boundary_mm':threshold,'fail':int((v<threshold).sum()),'total':len(v)}
def stack(n=50000,seed=78,calibrated=False,liner_mm=.08,*,added_mismatch_mm=0.,cube_width_mm=None):
    rng=np.random.default_rng(seed)
    norm=lambda sd,cols=1:rng.normal(0,sd,(n,cols))
    # Shared scale & extrusion biases. Same batch for mating parts.
    xy=norm(.00075) if calibrated else norm(.0019)-.001
    zerr=norm(.00065 if calibrated else .0012)
    bias=norm(.025 if calibrated else .055)+(.018 if calibrated else .067)
    e=.045 if calibrated else .083
    ze=.027 if calibrated else .058
    def inner(d,k=1):return d*(1+xy)-2*bias+norm(e,k)
    def outer(d,k=1):return d*(1+xy)+bias+norm(e,k)
    def z(d,k=1):return d*(1+zerr)+norm(ze,k)
    slab=z(12.6,4)+z(2,4)
    sleeves=np.hstack([z(14.4,1),z(11),z(14.4,1)])
    pack=(slab.sum(1)+sleeves.sum(1))[:,None]
    length=pack+z(8,2).sum(1)[:,None]
    axial=z(129)-z(6.4)-z(7.10)-length
    seat=pack+z(2.2,2).sum(1)[:,None]-z(102.2)
    shafts=outer(23.6);openings=inner(24.5,2)
    eccentric=abs(norm(.047 if calibrated else .12,2))
    clearance=(openings-shafts)/2-liner_mm-eccentric
    # Account for an observed or allowed mismatch after assembly and alignment.
    mismatch=abs(norm(.064 if calibrated else .176))+.015+added_mismatch_mm
    journal=clearance.min(1)[:,None]-mismatch/2
    slot=inner(2.30,4)-rng.uniform(1.47,1.73,(n,1))
    shaftflat=rng.uniform(2.91,3.015,(n,1))
    dogs=inner(5.2,2)-outer(4.4,2)-2*abs(norm(.044 if calibrated else .105,2))
    end=inner(24.05)-shafts
    # Groove seating and lift: a small X/Y tolerance on every one of 64 cubes.
    cube=rng.uniform(9.90,10.10,(n,64))
    if cube_width_mm is not None:cube.fill(cube_width_mm)
    magnet=(inner(10.5,64)-cube).min(1)[:,None]
    extra=inner(3.38)-shaftflat
    insert=inner(20.4)-outer(19.5)-.2
    coax=(inner(26.2)-shafts)/2-.45-abs(norm(.09 if calibrated else .20))
    parts={'journal_effective_radius':(journal,.06),'former_end_clearance':(seat,.02),
           'rotor_end_clearance':(axial,.35),'dog_total_min':(dogs.min(1)[:,None],.14),
           'cap_total':(end,.05),'drive_flat_total':(extra,.025),
           'magnet_min_total':(magnet,.06),'plate_slot_total':(slot.min(1)[:,None],.12),
           'insert_total':(insert,.12),'running_bore_radius':(coax,.15)}
    result={k:q(x,t) for k,(x,t) in parts.items()}
    result['all_screened']=int(np.logical_and.reduce([x>=t for x,t in parts.values()]).sum())
    return result
if __name__=='__main__':
    a=dict(gaps=static(),raw=stack(),calibrated=stack(calibrated=True))
    for k in ['raw','calibrated']:print(k,{n:v['fail']if isinstance(v,dict)else v for n,v in a[k].items()})
    print(a['gaps'])
    (OUT/'fit.json').write_text(json.dumps(a,indent=2)+'\n')
