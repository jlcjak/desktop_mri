"""Harness length, bends and reach in the scanner frame. Physical wires remain
stationary. Swept journal volumes account for radial eccentricity separately.
The saved centrelines are for the collision check and the animation rig.
"""
import numpy as np
from pathlib import Path
import json
from scipy.spatial import cKDTree
from itertools import combinations
here=Path(__file__).parent
base=here.parent/'design'
out=here/'results'
def direction(x):
    return x/np.linalg.norm(x)
def trace(row,step):
    a=row['points']
    p=np.array([v[:3]for v in a],float)
    current=p[0]
    q=[current]
    turns=[]
    L=0.
    def line(end):
        nonlocal current,L
        d=np.linalg.norm(end-current)
        L+=d
        q.extend(np.linspace(current,end,max(2,int(np.ceil(d/step))+1))[1:])
        current=end
    for i in range(1,len(a)-1):
        radius=a[i][3] if len(a[i])>3 else row['rr']
        assert radius>row['od']/2
        m=p[i]
        u=direction(p[i]-p[i-1])
        w=direction(p[i+1]-p[i])
        angle=np.arccos(np.clip(u@w,-1,1))
        v=direction(w-u*(u@w))
        cut=radius*np.tan(angle/2)
        start=m-cut*u
        end=m+cut*w
        assert (start-current)@u>-.000001
        line(start)
        L+=radius*angle
        t=np.linspace(0,angle,max(4,int(np.ceil(radius*angle/step))+1))[1:]
        shape=start+radius*((1-np.cos(t))[:,None]*v+np.sin(t)[:,None]*u)
        assert np.linalg.norm(shape[-1]-end)<.00001
        q.extend(shape)
        turns.append(dict(centre=(start+radius*v).tolist(),angle_deg=np.degrees(angle),radius=radius))
        current=end
    assert (p[-1]-current)@w>-.000001
    line(p[-1])
    q=np.array(q)
    assert np.max(np.linalg.norm(np.diff(q,axis=0),axis=1))<=step+1.e-6
    cable_radius=row['od']/2
    def static_cyl(r,zmin,zmax):
        radial=np.linalg.norm(q[:,:2],axis=1)-r
        axial=np.maximum(zmin-q[:,2],q[:,2]-zmax)
        v=np.hypot(np.maximum(radial,0.),np.maximum(axial,0.))+np.minimum(0.,np.maximum(radial,axial))
        return float(v.min()-cable_radius-step*.5)
    moving=dict(barrel=static_cyl(11.8+.40,-64.7,65.7),
                flange=static_cyl(16+.40,-64.7,-56.9),cap=static_cyl(15+.40,57.2,68.7),
                collar=static_cyl(11.9+.3,-73.3,-63.9),coupler=static_cyl(7+.3,-131,-70.8),
                driveshaft=static_cyl(2.5+.1,-133.8,-123.8))
    # Includes the 0.7 mm possible axial float envelope on each side.
    assert min(moving.values())>0,moving
    mx=cable_radius+.1
    inside=(q[:,2]>=49.2-mx)&(q[:,2]<=57.2+mx)
    slot=None
    if row['key'] in ('SEND','TANK'):
        slot=min(5-np.max(abs(q[inside,0])),2.30-np.max(abs(q[inside,1]+18.95)))-cable_radius
        assert slot>0
    return q,dict(length_mm=L,slack_mm=row.get("stock",L)-L,min_bend_mm=min(t['radius'] for t in turns),
                  full_turn_lower_bound_mm=moving,slot_clear_mm=slot,turns=turns)
def run():
    data=json.loads((base/'harness.json').read_text())
    fine={};stats={};radii={};screen=[]
    for row in data:
        k=row['key']
        fine[k],stat=trace(row,.06)
        stats[k]=stat
        print(k,'length %0.1f, spare %0.1f mm, moving envelope clearance >= %0.2f mm'%
              (stat['length_mm'],stat['slack_mm'],min(stat['full_turn_lower_bound_mm'].values())))
        assert stat['slack_mm']>=0.
        coarse,_=trace(row,.5)
        radii[k]=row['od']/2
        screen.append(dict(**row,path=np.round(coarse,5).tolist()))
    inter={}
    for k,j in combinations(fine,2):
        d=cKDTree(fine[k]).query(fine[j])[0]
        gap=float(d.min()-radii[k]-radii[j]-.06)
        inter[k+'-'+j]=gap
        print(k,j,round(gap,3))
    assert min(inter.values())>0
    (out/'harness.json').write_text(json.dumps(dict(cables=stats,separation_mm=inter),indent=2)+'\n')
    (out/'paths.json').write_text(json.dumps(screen,separators=(',',':'))+'\n')
if __name__=='__main__':run()
