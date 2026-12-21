"""Forces on the four closed trays and on every ten mm cube. SI units with mm drawings.
The target cells are integrated against the other 63 full finite cuboids. The
result excludes steel tools, external magnets and an unrestrained hand approach.
"""
import numpy as np
from pathlib import Path
import magpylib as mag
from scipy.spatial.transform import Rotation
from magnet import geometry,BR
import json
OUT=Path(__file__).parent/'results'
def forces(m=3,*,edge_mm=10.,remanence=BR):
    p,angles,_=geometry()
    bodies=[mag.magnet.Cuboid(position=q*.001,dimension=(edge_mm*.001,)*3,polarization=(remanence,0,0),
        orientation=Rotation.from_euler('z',phi)) for q,phi in zip(p,angles)]
    F=np.zeros((64,64,3))
    T=np.zeros_like(F)
    for i,body in enumerate(bodies):
        ids=np.delete(np.arange(64),i)
        F[ids,i],T[ids,i]=mag.getFT([bodies[j] for j in ids],body,meshing=(m,m,m),pivot="centroid",eps=1e-6)
    return F,T
def summarize(F,T):
    f=F.sum(0)
    t=T.sum(0)
    p=geometry()[0]*.001
    combined=t+np.cross(p,f)
    interfaces=[]
    for i in [16,32,48]:
        force=F[:i,i:].sum((0,1))
        interfaces.append(force.tolist())
    norm=lambda q: float(np.linalg.norm(q,axis=-1).max())
    # Bounds with arbitrary subsets of the intended neighbours installed.
    return dict(max_cube_N=norm(f),max_cube_Nmm=1000*norm(t),max_axial_cube_N=float(np.max(abs(f[:,2]))),
            net_imbalance_N=norm(f.sum(0)),net_moment_imbalance_Nmm=1000*norm(combined.sum(0)),
            full_ring_N=f.reshape(4,16,3).sum(1).tolist(),interface_N=interfaces,
            partial_upper_bound_N=float(np.linalg.norm(F,axis=2).sum(0).max()),
            partial_upper_bound_Nmm=float(np.linalg.norm(T,axis=2).sum(0).max()*1000))
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    by={}
    for i in [2,3,5]:
        f,t=forces(i)
        by[str(i)]=summarize(f,t)
        print(i,by[str(i)]['max_cube_N'],by[str(i)]['max_cube_Nmm'],flush=True)
    np.savez_compressed(OUT/'cube-force.npz',F_N=f,T_Nm=t)
    (OUT/'magnetic-loads.json').write_text(json.dumps(by,indent=2))
    print(by['5'])
