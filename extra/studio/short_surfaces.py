"""Measure rendered harness against imported STEP and PCB meshes, including
the nominal winding ends and terminal approach. Uses actual mesh surfaces.
"""
exec(compile(open(view+'assets.py').read(),'assets.py','exec'))
from mathutils.bvhtree import BVHTree
import json
cables=json.loads((engineering/"paths-short.json").read_text())
def run():
    report={}
    for c in cables:
        label=c['key']
        p=[Vector((x[2],x[0],x[1])) for x in c['path']]
        R=c['od']/2
        sample=[p[0]]
        for a,b in zip(p,p[1:]):
            n=max(1,math.ceil((a-b).length/.06))
            sample.extend([a.lerp(b,k/n) for k in range(1,n+1)])
        report[label]={"points":len(sample),"near":{}}
        stat=report[label]['near']
        for row in placements:
            M=matrix(row["cad"])
            for proto in source[row["file"]]:
                minmax=list(zip(*[(M@Vector(q))*1000 for q in proto.bound_box]))
                bounds=[(min(q)-R-2.8,max(q)+R+2.8) for q in minmax]
                candidates=[(i,q) for i,q in enumerate(sample) if all(u<=x<=v for (u,v),x in zip(bounds,q))]
                if not candidates:continue
                vertices=[M@v.co*1000 for v in proto.data.vertices]
                bvh=BVHTree.FromPolygons(vertices,[tuple(f.vertices) for f in proto.data.polygons])
                results=[(bvh.find_nearest(q)[3]-R,i)for i,q in candidates]
                key=row['ref']+' / '+proto.name
                d,j=min(results)
                if d>=3:continue
                negative=[k for v,k in results if v<-.015]
                stat[key]=[round(d,4),j,len(sample),[round(x,3) for x in sample[j]],(min(negative),max(negative)) if negative else []]
    (engineering/'harness-short-surfaces.json').write_text(json.dumps(report,indent=2)+'\n')
    return {k:{name:v for name,v in q['near'].items() if v[0]<.16}for k,q in report.items()}
result=run()

