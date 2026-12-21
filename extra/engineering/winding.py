"""Report winding checks or emit only the list of track/via geometries for the PCB editor API."""
import sys,json
import numpy as np
from shapely.geometry import LineString, Point
from gradient import WIDTH,finished,entire
ORIGIN=[150,100]
def width(n,l):
    return .65 if n=='A' and l=='F' else WIDTH[n]
def at(p):
    return np.round(p+ORIGIN,4).tolist()
def elements():
    for axis in ['T','A']:
        runs=finished(axis)
        for i,(l,q) in enumerate(runs):
            net=axis+('_OUT' if i==len(runs)-1 else '_IN')
            for f,t in zip(q,q[1:]):
                yield dict(track={'from':at(f),'to':at(t),'layer':l+'.Cu','width':width(axis,l),'net':net})
            if i<len(runs)-2:
                yield dict(via={'at':at(q[-1]),'net':net,'size':.74 if axis=='T' else 1.,'drill':.34 if axis=='T' else .45})
def check():
    # Keep track of consecutive segments in winding order, including layer changes.
    rows=[]
    for axis in ['T','A']:
        for l,q in entire(axis):
            assert LineString(q).is_simple
            for f,t in zip(q,q[1:]):
                rows.append((l,LineString([f,t]),width(axis,l)/2,axis))
    for axis in ['T','A']:
        for l,q in finished(axis)[:-2]:
            rows.append(('V',Point(q[-1]),.37 if axis=='T' else .5,axis))
    minima={}
    for i,(l,g,r,n) in enumerate(rows):
        for j,(k,h,t,m) in enumerate(rows[:i]):
            if l!=k and 'V' not in (l,k):continue
            if (n==m and i==j+1 and l!='V') or (l=='V' and n==m and g.distance(h)<.00001):
                continue
            d=round(g.distance(h)-r-t,4)
            key=''.join(sorted((n,m)))
            if d<minima.get(key,100.):minima[key]=d
            assert d>=.17, (i,j,l,n,k,m,g,h,d)
    print('Minimum copper gaps (mm)',minima)
if __name__=='__main__':
    if '--geometry' in sys.argv:print(json.dumps(list(elements())))
    else:check()
