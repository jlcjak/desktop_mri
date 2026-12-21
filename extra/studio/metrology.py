"""Blender-side metrology against the captured native assembly summary.
The input file records the closed design bodies without renderer filleting.
Each installed mechanical instance appears once, including the 64 cubes.
Only the aggregate envelopes are comparable between GLB and STEP for PCBs.
"""
exec(compile(open(view+'assets.py').read(),'assets.py','exec'))
import numpy as np
from collections import Counter

def source_data(o):
    me=o.data
    xyz=np.empty(3*len(me.vertices),dtype=np.float32)
    me.vertices.foreach_get('co',xyz)
    xyz=xyz.reshape(-1,3).astype(float)*1000.
    me.calc_loop_triangles()
    tri=np.empty(3*len(me.loop_triangles),dtype=np.int32)
    me.loop_triangles.foreach_get('vertices',tri)
    a,b,c=(xyz[i]for i in tri.reshape(-1,3).T)
    com=xyz.mean(0)
    vol=abs(np.sum((a-com)*np.cross(b-com,c-com))/6.)
    return xyz,float(vol)
def run():
    data=json.loads((engineering.parent/'data/assembly.json').read_text())
    bodies=data['bodies']
    assert all(v['closed']for v in bodies)
    names=[v['name'].split(' (')[0] for v in bodies]
    g=[i for i,n in enumerate(names) if n=='gradient_PCB']
    ctr=names.index('console_PCB')
    motor=[[i for i,n in enumerate(names)if n in {'Reduction case','Front stamping',
            'Output guide','Side seam','Cable cap','Strain relief'}]]
    assert len(motor[0])==6 and len(g)==2
    assert (g,ctr)==([66,68],268)
    special={'MOTOR':motor[0],'G1':[65,66],'G2':[67,68],'CTRL':list(range(69,269))}
    free=set(range(len(bodies)))-set(sum(special.values(),[]))
    sourcegeo={key:[source_data(o) for o in group] for key,group in source.items()}
    def aggregate(ids):
        a,b=[np.array([bodies[i][key]for i in ids])for key in ['lo','hi']]
        return np.r_[a.min(0),b.max(0)],sum(bodies[i]['volume_mm3']for i in ids)
    B=[aggregate([i])[0]for i in range(len(bodies))]
    parts=[]
    for spec in placements:
        ref=spec['ref']
        pieces=sourcegeo[spec['file']]
        M=np.array(spec['cad']).reshape(3,4)
        vertices=np.vstack([q for q,w in pieces])@M[:,:3].T+M[:,3]
        vol=sum(w for q,w in pieces)
        box=np.r_[vertices.min(0),vertices.max(0)]
        ids=special.get(ref)
        if ref in ['G1','G2']:
            keys=[k for k in ['G1','G2']]
            ids=min([special[k]for k in keys],key=lambda x:np.linalg.norm(box-aggregate(x)[0]))
        if ids is None:
            i=min(free,key=lambda i:np.linalg.norm(B[i]-box))
            ids=[i]
            free.remove(i)
        b,w=aggregate(ids)
        r=dict(ref=ref,model=spec['file'],bodies=ids,worst_axis_delta_mm=round(float(abs(b-box).max()),5),
            cad_bbox=b.tolist(),mesh_bbox=np.round(box,4).tolist(),
            CAD_volume=round(w,4),mesh_volume=round(vol,4),fractional_volume_difference=round(vol/w-1,6))
        if ref in ('CTRL','G1','G2'):
            for key in ['CAD_volume','mesh_volume','fractional_volume_difference']:r.pop(key)
        parts.append(r)
    assert not free
    assert sorted(i for p in parts for i in p['bodies'])==list(range(len(bodies)))
    nonpcb=[p for p in parts if 'CAD_volume' in p]
    delta=sorted(nonpcb,key=lambda d:d['worst_axis_delta_mm'],reverse=True)
    gap=sorted(nonpcb,key=lambda d:abs(d['fractional_volume_difference']),reverse=True)
    result={'target':'Exported reference pose before tube loading. Raw source mesh metrology before cosmetic materials and bevels. PCB results compare envelopes only.',
      'placements':len(parts),'closed_bodies':len(bodies),'mechanical':len(nonpcb),
      'max_mechanical_bbox_delta_mm':delta[0]['worst_axis_delta_mm'],
      'largest_abs_mechanical_volume_fraction':abs(gap[0]['fractional_volume_difference']),
      'board_envelope_deltas_mm':{r['ref']:r['worst_axis_delta_mm']for r in parts if 'CAD_volume'not in r}}
    (engineering/'pose-audit.json').write_text(json.dumps({**result,'comparison':parts},indent=2)+'\n')
    return result,[(a['ref'],a['worst_axis_delta_mm'],a['fractional_volume_difference'])for a in delta[:3]+gap[:3]+[p for p in parts if p['ref']=='GUARD']]

