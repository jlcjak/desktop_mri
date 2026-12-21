"""Lossless quasi-TEM partial-capacitance model for local PCB cross sections.

Rectangular copper and a conformal layer represented by a planar overfill.
Boundary at the bottom and coplanar guards is grounded, other distant boundaries
have zero flux. The capacitance matrix is obtained using bilinear electrostatic
energy in a rectangular grid. Conductors labelled 'aux' can be grounded or
charge-neutral. These local alternatives do not bound an actual cable system.
"""
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from usb import grid,EPS0,C0
from return_paths import compact
import json
from itertools import product

def matrices(ports,guard=(None,None),step=.028,height=1.51,copper=.035,mask=.015,er=4.4,erm=3.35):
    left,right=guard
    X=[a for _,lo,hi in ports for a in (lo,hi)]
    x1,x2=min(X),max(X)
    if left is not None:X.extend([left-.58,left])
    if right is not None:X.extend([right,right+.58])
    xsort=sorted(set(X))
    lo,hi=xsort[0],xsort[-1]
    x=grid([lo-8,lo-3.5,lo-.5]+xsort+[hi+.5,hi+3.5,hi+8],
           [step*12,step*5,step*1.35]+[step]*(len(xsort)-1)+[step*1.35,step*5,step*12])
    y=grid([-height,-min(height,.25),0,copper,copper+mask,.30,1,3,7],
           [step*3,step,step*.37,step*.32,step,step*2,step*5,step*12])
    X,Y=np.meshgrid(x,y)
    cu=(Y>=-1.e-10)&(Y<=copper+1.e-10)
    ground=(Y==-height)
    if left is not None:ground|=cu&(X<=left+1.e-10)
    if right is not None:ground|=cu&(X>=right-1.e-10)
    names=list(dict.fromkeys(n for n,_,_ in ports))
    basis=np.zeros((X.size,len(names)))
    for n,lo,hi in ports:
        covered=cu&(X>=lo-1e-10)&(X<=hi+1e-10)
        assert not np.any(covered&ground) and not basis[covered.ravel()].any()
        basis[covered.ravel(),names.index(n)]=1
    free=np.flatnonzero(~ground.ravel()&(basis.sum(axis=1)==0))
    i=np.arange(X.size).reshape(X.shape)
    a=np.r_[i[:,:-1].ravel(),i[:-1,:].ravel()]
    b=np.r_[i[:,1:].ravel(),i[1:,:].ravel()]
    dx=np.diff(x)[None,:];dy=np.diff(y)[:,None]
    def C(bulk,surface):
        yy=(y[:-1]+y[1:])[:,None]/2
        e=np.where(yy<0,bulk,np.where(yy<copper+mask,surface,1.))
        g=e*dy/(2*dx); h=e*dx/(2*dy)
        w=np.r_[(np.pad(g,((0,1),(0,0)))+np.pad(g,((1,0),(0,0)))).ravel(),
                (np.pad(h,((0,0),(0,1)))+np.pad(h,((0,0),(1,0)))).ravel()]
        A=coo_matrix((np.r_[w,w,-w,-w],(np.r_[a,b,a,b],np.r_[a,b,b,a])),
                     shape=(X.size,X.size)).tocsr()
        phi=basis.copy()
        phi[free]=spsolve(A[free,:][:,free],-(A@basis)[free]).reshape(len(free),-1)
        return EPS0*((phi[a]-phi[b]).T*w)@(phi[a]-phi[b])
    return C(1.,1.),C(er,erm)
def power(m,n):
    d,w=np.linalg.eigh(m)
    assert min(d)>0
    return (w*d**n)@w.T
def calc(mat,count=2,floating=False):
    def reduce(c):
        if not floating:return c[:count,:count]
        return np.linalg.inv(np.linalg.inv(c)[:count,:count])
    Cvac,C=[reduce(c) for c in mat]
    L=np.linalg.inv(Cvac)/C0**2
    root=power(C,.5)
    inv=power(C,-.5)
    z=inv@power(root@L@root,.5)@inv
    assert np.allclose(z@C@z,L,atol=1.e-17)
    modes=np.sqrt(np.linalg.eigvalsh(root@L@root))*1.e9
    props=dict(ps_mm=sorted(modes.tolist()),L_nH_mm=(L*1e6).tolist(),C_pF_mm=(C*1e9).tolist(),Z_ohm=z.tolist())
    if count==2:
        odd=np.array([1.,-1.])
        props.update(differential_ohm=odd@z@odd,
            common_voltage_fraction=abs(np.mean(z@odd))/(odd@z@odd),
            coupling_pF_mm=-C[0,1]*1e9)
    return props
def usb(upper='main',**k):
    p=k.pop('pitch',1.9)/2
    w=k.pop('width',1.08)/2
    edge=k.pop('etch',0)
    w+=edge
    ports=[('p',-p-w,-p+w),('n',p-w,p+w)]
    if upper=='escape':
        return matrices(ports,(-.5705,.5705),**k)
    if upper=='narrow':
        return matrices(ports,(-1.72,1.72),**k)
    if upper=='launch':
        ports.append(('island',-.3195,.3195))
        return matrices(ports,(-1.1805,1.1805),**k)
    ports.append(('aux',-.1-edge,.1+edge))
    r=1.6705-edge
    if upper=='main':left=-r
    elif upper=='prior':
        left=-2.6055+edge
        ports.append(('aux',-2.425-edge,-2.225+edge))
    elif upper=='no guard':left=r=None
    else:raise KeyError(upper)
    return matrices(ports,(left,r),**k)
def sensitivity(mode):
    rows=[]
    for er,h,etch in product([4.1,4.7],[1.37,1.65],[-.023,.023]):
        mat=usb(mode,er=er,height=h,etch=etch,step=.034)
        rows.append(dict(er=er,h=h,etch=etch,grounded=calc(mat)['differential_ohm'],neutral=calc(mat,2,True)['differential_ohm']))
    return rows
def check_sections():
    from return_paths import traces,copper,F,union_all,LineString,sh,data
    front=union_all(copper()[2][0])
    _,body=traces(data)
    # Straight tracks only, away from component pad transitions.
    def station(x,centre=70.5,vertical=False):
        a,b=((centre-1.6,x),(centre+1.6,x)) if vertical else ((x,centre-3),(x,centre+3))
        line=LineString([(x-75,y-55)for x,y in (a,b)])
        i=0 if vertical else 1
        def values(g):
            return sorted([(round(c.bounds[i]+[75,55][i]-centre,5),round(c.bounds[i+2]+[75,55][i]-centre,5))
                for c in sh.get_parts(line.intersection(g)) if c.length>0])
        return values(front),{n:values(g) for n,g in body[F].items() if g.intersects(line)}
    stations={'escape':station(75,197.755,True),'main':station(205),'launch':station(215)}
    for nm,(e,h,net) in {'main':(1.6705,1.49,'/DP'),'launch':(1.1805,1.,'/DP'),'escape':(.5705,.39,'USB_P')}.items():
        ground,sig=stations[nm]
        assert -e in [x for a,x in ground] and e in [x for x,b in ground],ground
        assert sig[net][0][0]==-h
    # Guard continuity excluding the variable transition near the bypass pad.
    x=np.linspace(201.85,209.92,201)
    ok=np.array([all(c in [v for a in station(t)[0]for v in a] for c in [-1.6705,1.6705]) for t in x])
    return dict(cuts=stations,n_main=len(x),both_guards_at_nominal=int(ok.sum()),
                last_x_contiguous_mm=x[np.nonzero(~ok)[0][0]-1] if not np.all(ok) else x[-1])
def main():
    report={}
    for mode in ['prior','main','no guard','escape','launch','narrow']:
        kw={'escape':{'width':.30,'pitch':.48},'launch':{'width':.50,'pitch':1.50},'narrow':{'width':.16,'pitch':1.50}}.get(mode,{})
        mat=usb(mode,step=.020,**kw)
        item={'AC_ground':calc(mat),'neutral':calc(mat,2,True)}
        if not kw:
            item['mesh']=[dict(step=s,ohm=calc(usb(mode,step=s))['differential_ohm']) for s in [.042,.027,.014]]
            if mode!='no guard':item['sensitivity']=sensitivity(mode)
        report[mode]=item
        print(mode,compact(item['AC_ground']),round(item['neutral']['differential_ohm'],2),flush=True)
    report['verification']=check_sections()
    (Path(__file__).parent/'results/lines.json').write_text(json.dumps(compact(report),indent=2)+'\n')
if __name__=='__main__':main()
