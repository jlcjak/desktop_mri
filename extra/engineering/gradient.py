"""Generate physical copper winding paths and evaluate their fields with straight segment Biot-Savart.
PCB x is tangential, y increases toward the bottom of the sheet. F.Cu faces out.
The coordinate origin is the center of the magnet and gradient board.
"""
import numpy as np
from itertools import product
XC=20.
SPECS={'T':dict(n=10,pitch=.90,inner=6.2,outer=29.,height=45.5),
       'A':dict(n=12,pitch=1.25,inner=5.8,outer=45.,height=26.2)}
WIDTH={'T':.65,'A':.85}
def lobes(n,pitch,inner,outer,height):
    points=[[(-inner,-height)],[(inner,-height)]]
    for i in range(n):
        d=i*pitch
        a,b,c=inner+d,outer-d,height-d
        points[0].extend([(-b,-c),(-b,c),(-a,c)])
        points[1].extend([(a,c),(b,c)])
        if i<n-1:
            points[0].append((-a,-c+pitch))
            points[1].extend([(b,-c),(a+pitch,-c)])
        else:
            points[0].append((-a,0))
            points[1].append((b,0))
    return [np.round(l,4) for l in points]
def copper(axis,**kwargs):
    l,r=lobes(**(SPECS[axis]|kwargs))
    if axis=='A':
        l,r=[np.stack([-p[:,1],p[:,0]],1) for p in (l,r)]
    front,back=('F','B') if axis=='T' else ('B','F')
    return [(front,l),(back,np.array([l[-1],r[-1]])),(front,r[::-1])]
def finished(axis):
    # Each subpath is a continuous piece of copper. Net ties at the end separate the schematic nets.
    (a,L),(b,M),(_,R)=copper(axis)
    if axis=='T':
        lin=[(-3.75,-59),(-3.75,-55.5),(-6.2,-53.05)]
        lout=[(6.2,-47.3),(4,-49.5),(.25,-49.5),(-1.25,-51)]
        ret=[(-1.25,-52),(-1.25,-59)]
    else:
        lin=[(1.25,-59),(1.25,-51),(5,-47.25),(26.25,-47.25),(27.5,-46),(27.5,-5.8)]
        lout=[(29.2,5.8),(29.2,-46.5),(25.7,-50),(8,-50),(7,-51)]
        ret=[(3.75,-52),(3.75,-59)]
    result=[(a,np.vstack([lin,L])),(b,M),(a,np.vstack([R,lout]))]
    if axis=='A':result.append(('F',np.array([[7,-51],[3.75,-51]])))
    return result+[('F',np.array(ret))]
def entire(axis):
    tr=finished(axis)
    return tr[:-1]+[('F',np.vstack([tr[-2][1][-1],tr[-1][1]]))]
def path3(traces,sign,xc=XC):
    return np.vstack([np.column_stack([np.full(len(q),sign*(xc+(.8 if layer=='F' else -.8))),q[:,0]*sign,-q[:,1]]) for layer,q in traces])
def field(path,points):
    # mm to T/A conversion. Exact finite straight wire integral
    p=path[:-1]; v=path[1:]-p; L=np.linalg.norm(v,axis=1)
    p,v,L=p[L>1e-10],v[L>1e-10],L[L>1e-10]
    u=v/L[:,None]; s=points[:,None,:]-p
    t=np.sum(u*s,axis=2)
    d=np.cross(u,s)
    r2=np.sum(d*d,axis=2)
    amp=(t/np.sqrt(r2+t*t)-(t-L)/np.sqrt(r2+(t-L)**2))/np.maximum(r2,1e-14)
    return (d*amp[:,:,None]).sum(1)*1e-4
def pair(axis,points,xc=XC,traces=None,**kwargs):
    if traces is None:traces=copper(axis,**kwargs)
    return sum(field(path3(traces,sign,xc),points)*(1 if axis=='T' else sign) for sign in [1,-1])
def grid(r,h,m=5):
    return np.array([[x,y,z] for x,y,z in product(np.linspace(-r,r,m),np.linspace(-r,r,m),np.linspace(-h,h,m)) if x*x+y*y<=r*r+.01])
def summary(axis,points,**kwargs):
    B=pair(axis,points,**kwargs)[:,0]
    A=np.column_stack([points,np.ones(len(points))])
    coef=np.linalg.lstsq(A,B,rcond=None)[0]
    gain=coef[1 if axis=='T' else 2]
    error=(B-A@coef)/gain
    return np.round(coef*1e6,3), np.round([np.std(error),np.max(abs(error))],3)
if __name__=='__main__':
    for axis in ['T','A']:
        for pts in [grid(6,6),grid(9,8),grid(10,11)]:
            print(axis,np.ptp(pts,axis=0),summary(axis,pts,traces=entire(axis)))
        L=sum(np.linalg.norm(np.diff(q,axis=0),axis=1).sum() for l,q in entire(axis))
        print('mm and estimated ohms per plate',L,1.724e-5*L/(WIDTH[axis]*.035))
