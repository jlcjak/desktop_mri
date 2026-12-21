"""Bounds for the manual movement in studio/loading.py and the first six
seconds of indexing. Uses measured animation transforms plus the smooth
path evaluated between frames. Distances mm, coordinates in the bore frame.
These are ideal coaxial envelopes. No inference of grip, friction, water
containment, hand safety, or actual print concentricity.
"""
from pathlib import Path
import ast, json, numpy as np
from specimen import surface, outline

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'engineering'/'results'
d=json.loads((ROOT/'design/dimensions.json').read_text())
c,b,f=d['caddy'],d['bearing'],d['frame']

# Only the two pure functions are needed from the Blender scene source.
module=ast.parse((ROOT/'studio/loading.py').read_text())
helpers=ast.Module([n for n in module.body if isinstance(n,ast.FunctionDef)
                    and n.name in {'manual','ease'}],type_ignores=[])
scope={}
exec(compile(helpers,'loading.py','exec'),scope)
manual=scope['manual']

def cross_sections(n):
    xmax,ymax,rmax=0.,0.,0.
    ymin=1e3
    for z in np.array_split(np.linspace(-10.65,9.7,n),12):
        z=z[:,None]
        centre,width,_=outline(z)
        v=np.linspace(-1,1,n)[None,:]
        x=centre+width*v*(1+.024*np.sign(v)*np.sin(z*1.53))
        hi,lo,*_=surface(x,z)
        xmax=max(xmax,np.max(abs(x)))
        ymax=max(ymax,np.max(hi))
        ymin=min(ymin,np.min(lo))
        rmax=max(rmax,np.max(np.hypot(x,np.maximum(abs(lo),abs(hi)))))
    return dict(max_abs_x=float(xmax),y_top=float(ymax),y_under=float(ymin),max_radius=float(rmax))

def run():
    frames=np.genfromtxt(OUT/'loader.csv',names=True,delimiter=',')
    assert len(frames)==451
    err=0.
    for row in frames:
        for ref,(dz,dx,dy) in manual(row['time']).items():
            zref={'LEAF':0.,'CAP':b['cap_face'],'INSERT1':b['cup_floor'],'INSERT2':b['cup_floor']}[ref]
            err=max(err,abs(row[ref+'_z']-dz-zref),abs(row[ref+'_x']-dx),abs(row[ref+'_y']-dy))
    assert err<.0002,err

    ph=cross_sections(1201)
    ph2=cross_sections(601)
    R=ph['max_radius']
    assert R<c['bore']/2
    t=np.arange(15001)*.001
    travel=[manual(float(i)) for i in t]
    z,x,h=np.array([p['INSERT1'] for p in travel]).T
    zl,xl,hl=np.array([p['LEAF'] for p in travel]).T
    zc,xc,hc=np.array([p['CAP'] for p in travel]).T
    assert np.max(abs(z-zl))+np.max(abs(xl))+np.max(abs(xc))+np.max(abs(hc))==0.
    assert np.all((np.array([p['INSERT2'] for p in travel]).T==[z,np.zeros(len(z)),np.zeros(len(z))]))
    # When tip is lifted into free space there is no upper shell nearby.
    # Until the leaf is seated and transverse offset has gone to zero, use
    # a vertical separation bound to the entire upper half. Thereafter the
    # upper trough moves straight towards an already centred leaf. Its
    # entire loaded positive-y section is contained by the R bound. Likewise
    # for the lower half. At the seam the flat faces have a 0.2 mm gap.
    free=(x!=0.)|(hl!=0.)
    floor=z+b['cup_floor']
    lip=floor+c['length']
    mouth=zc+b['cap_stop']
    closed=((x==0.)&(h==0.)&(hl==0.))
    seat=zc+b['cap_stop']+b['cap_depth']
    assert np.all(closed[(floor<=b['rotor_end'])|(mouth<=lip)])
    assert np.all(z[t>=9.]==0.) and np.all(zc[t>=9.]==0.)
    assert np.all(z>=0.) and np.all(zc>=0.)
    guards={
      'vertical_approach_to_upper':np.min((h+c['split_gap']/2.-hl-ph['y_top'])[free]),
      'split_separation':min(h)+c['split_gap'],
      'specimen_to_split_trough_radial':c['bore']/2-R,
      'specimen_to_endwall':c['centre_from_rear']-c['base']-10.65,
      'open_insert_to_barrel_axial':min(floor[~closed]-b['rotor_end']),
      'open_insert_to_cap_axial':min(mouth[~closed]-lip[~closed]),
      'closed_insert_to_barrel_radial':(b['rotor_i']-c['od'])/2.,
      'cap_to_barrel_radial_unlined':(b['cap_id']-b['rotor_d'])/2.,
      'cap_to_front_stand_axial':min(mouth)-f['front_z0'],
      'barrel_to_cap_floor':min(seat)-b['rotor_end'],
      'insert_to_cap_floor':min(seat-lip),
    }
    assert min(guards.values())>0.,guards
    # Worst-case illustrative bounds, separate from the measured print check.
    delta={k:{'diameter_error_each':v,
         'insert_free_radial':guards['closed_insert_to_barrel_radial']-v,
         'cap_free_radial_unlined':guards['cap_to_barrel_radial_unlined']-v,
         'cap_effective_with_one_liner':guards['cap_to_barrel_radial_unlined']-v-b['liner_mm']}
         for k,v in [('tuned',.1),('tight',.2),('rough',.30)]}
    result=dict(units='mm',timeline_samples=len(t),frame_checks=len(frames),
          maximum_pose_error=float(err),specimen=ph,
          two_grid_radial_difference=abs(R-ph2['max_radius']),
          minimum_nominal_surface_gaps=guards,
          intentional_contact='Split insert heel seats against the rotating barrel floor at z=-56.',
          diametral_error_cases=delta,
          interpretation='Rigid coaxial motion with a centred, restrained specimen. Gap estimates exclude shims, hand offsets and flex. Final cap is a fitted retainer. Negative values in the tolerance table mean interference. Always fit empty, use a thin removable shim and verify independent retention before powered movement.')
    (OUT/'insertion.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':run()
