"""Cross-check ring order and the direction of every pole with saved placements.

Field units mT. Coordinates in mm are the scanner frame, viewed from the cap.
A field probe detects gross assembly faults. The centre value alone is not a
homogeneity measurement and cannot certify 64 polarities.
"""
from pathlib import Path
import numpy as np, json, csv, itertools, math
from magnet import GAMMA,BR,mag,Rotation,cubes,geometry
here=Path(__file__).parent
base=here.parent/'design'
res=here/'results'
dims=json.loads((base/'dimensions.json').read_text())
items={b['ref']:np.array(b['scanner']).reshape(3,4)for b in json.loads((base/'placements.json').read_text())}
def rings():
    card=np.stack([items[f'M{i+1}']for i in range(64)])
    p,angles,pol=geometry()
    assert np.allclose(p,card[:,:,3],rtol=0,atol=1.e-6)
    assert np.allclose(pol,BR*card[:,:,0],rtol=0,atol=1.e-6)
    assert np.allclose(card[:,:,2],np.array([0,0,1]))
    assert np.allclose(np.linalg.det(card[:,:,:3]),1)
    for i in range(4):
        pan=items[f'PAN{i+1}'];lid=items[f'LID{i+1}']
        assert np.allclose(lid[:,2],[0,0,1])and np.allclose(pan[:,2],[0,0,1])
        assert abs(lid[2,3]-pan[2,3]-dims['rings']['tray'])<1e-6
        assert np.allclose(pan[2,3]+7.2,p[i*16:(i+1)*16,2])
    return card
def B(src,pts):
    n=len(pts)
    return 1000*mag.func.cuboid_field('B',observers=np.tile(pts,(len(src),1)),dimensions=(10,10,10),
        polarizations=(BR,0,0),positions=np.repeat(src[:,:,3],n,axis=0),
        orientations=Rotation.from_matrix(np.repeat(src[:,:,:3],n,axis=0))).reshape(len(src),n,3)
def roll(src,c):
    rot=np.diag([-1,1,-1])
    q=np.einsum('ij,sjk->sik',rot,src)
    q[:,2,3]+=2*c
    return q
def main():
    card=rings()
    holes=np.array(dims['frame']['rod_holes'])
    # 180 degrees about the vertical in the plate does not change hole locations.
    assert sorted(map(tuple,holes))==sorted(map(tuple,holes*[-1,1]))
    probe=np.array([[0.,0.,0.]])
    ideal=B(card,probe)[:,0]
    assert np.allclose(1000*cubes(probe),ideal.sum(0),atol=1e-7)
    by=ideal.reshape(4,16,3).sum(1)
    acc=by.cumsum(axis=0)
    rev=[];audit=[];lookup=[];alone=[]
    for j in range(4):
        s=card[16*j:16*(j+1)]
        z=s[0,2,3]
        f=items[f'PAN{j+1}'][2,3]+7.3
        backwards=roll(s,f)
        rev.append(B(backwards,probe).sum(0)[0])
        zero=probe+[0.,0.,z]
        single=B(s,zero).sum(0)[0]
        reversed_ring=B(backwards,probe+[0.,0.,2*f-z]).sum(0)[0]
        assert np.allclose(single,-reversed_ring,atol=1e-8)
        alone.append(float(single[0]))
        # Tolerance box on probe position, offsets +/- 1 mm in all three axes
        # at 27 grid points. Range below is illustrative and isn't a bound.
        q=zero+np.array(list(itertools.product([-1.,0.,1.],repeat=3)))
        g=B(s,q).sum(0)
        p=B(s,zero)[:,0]
        v=single[None]-2*p
        # A nearby pole mistake can evade a measurement made only at the centre.
        audit.append(dict(index=j+1,radius_mm=round(np.linalg.norm(s[0,:2,3]),3),cube_z_mm=z,
            isolated_signed_mT=single[0],flipped_isolated_mT=reversed_ring[0],
            probe_1mm_grid_mT=[g[:,0].min(),g[:,0].max()],
            sign_correct_even_with_one_wrong_cube=int((v[:,0]>0).sum()),
            accumulated_signed_at_z0_mT=acc[j,0],individual_contribution_mT=by[j,0],
            single_bad_tray_signed_final_mT=acc[-1,0]-by[j,0]+rev[j][0],
            bad_tray_including_at_stage_mT=acc[j,0]-by[j,0]+rev[j][0]))
        for i,k in enumerate(s):
            radial=math.degrees(math.atan2(k[1,3],k[0,3]))%360
            angle=math.degrees(math.atan2(k[1,0],k[0,0]))%360
            assert np.isclose(radial,i*22.5)
            assert np.isclose(angle,45*(i%8))
            lookup.append(dict(ref=f'M{16*j+i+1}',tray=j+1,slot=i+1,
                  x=round(k[0,3],4),y=round(k[1,3],4),z=round(z,3),slot_angle_deg=round(radial,3),
                  N_deg_CCW_from_right=round(angle,3),N_direction=['E','NE','N','NW','W','SW','S','SE'][i%8]))
    variants=[]
    for binary in itertools.product([0,1],repeat=4):
        a=np.array([rev[i] if bad else by[i]for i,bad in enumerate(binary)]).sum(0)
        variants.append(dict(backwards=[i+1 for i,v in enumerate(binary)if v],at_centre_mT=a.tolist(),
                           proton_Hz=np.linalg.norm(a)*1.e-3*GAMMA))
    assert len(lookup)==64
    assert min(alone)>0
    assert all(v['at_centre_mT'][0]<.8*acc[-1,0] for v in variants[1:])
    # All wrong can recover the *magnitude* while reversing the direction.
    assert abs(variants[0]['proton_Hz']-variants[-1]['proton_Hz'])<2000
    with (res/'pole-map.csv').open('w',newline='')as f:
        c=csv.DictWriter(f,fieldnames=lookup[0]);c.writeheader();c.writerows(lookup)
    out=dict(Br_T=BR,field_reference='positive to right as seen from cap',units='mm, mT, Hz',
             stages=audit,all_combinations=variants,method='Exact finite cuboids. A reversed tray rotates 180 degrees about Y at the midpoint of the tray and lid envelope. All trays constrained to the four rods.',
             uncertainty='Illustrative. Field scales with lot remanence. Confirm pole direction on each cube before capture. Excludes ferromagnetic parts, earth field and defects.')
    print('Alone mT, cumulative mT, one reversed mT')
    for row in audit:print(row['index'],*[round(row[k],4)for k in ('isolated_signed_mT','accumulated_signed_at_z0_mT','single_bad_tray_signed_final_mT')])
    (res/'polarity.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()

