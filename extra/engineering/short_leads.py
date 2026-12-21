"""Shorter, crossed 4-way leads following the exact same pin assignment.
This alternative cable dressing is for short leads supplied as 200 mm overall.
"""
import routing as R
import json,numpy as np
from itertools import combinations
from scipy.spatial import cKDTree
def shorter():
    data=json.loads((R.base/'harness.json').read_text())
    for item in data:
        if item['key']=='G1':
            item['points']=item['points'][:2]+[[45,0,66.4,11],[37,-29,97,19],[-7,-55,154,17],item['points'][-1]]
        if item['key']=='G2':
            item['points']=item['points'][:2]+[[-47,0,67.1,10],[-31,-8,101,17],[13,-43,154,21],item['points'][-1]]
    return data
def write(data):
    q={};s={};cables=[]
    for item in data:
        name=item['key']
        p,stats=R.trace(item,.06)
        q[name]=p
        s[name]=stats
        coarse=R.trace(item,.5)[0]
        cables.append(dict(**item,path=np.round(coarse,5).tolist()))
        print(name,round(stats['length_mm'],2),round(min(stats['full_turn_lower_bound_mm'].values()),2))
    r={a['key']:a['od']/2 for a in data}
    clearance={k+'-'+j:round(float(cKDTree(q[k]).query(q[j])[0].min()-r[k]-r[j]-.06),3) for k,j in combinations(q,2)}
    print(clearance)
    assert min(clearance.values())>0
    assert max(s[k]['length_mm']for k in ('G1','G2'))<177
    (R.out/'harness-short.json').write_text(json.dumps(dict(cables=s,separation_mm=clearance),indent=2)+'\n')
    (R.out/'paths-short.json').write_text(json.dumps(cables,separators=(',',':'))+'\n')
if __name__=='__main__':write(shorter())

