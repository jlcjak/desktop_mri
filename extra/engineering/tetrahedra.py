"""SolidCraft STEP to tetrahedra for analysis only. Units mm, N and MPa.
No CAD or manufacturing geometry is generated here.
"""
from pathlib import Path
import numpy as np
import gmsh
from skfem import MeshTet
from hashlib import sha256
import os
ROOT=Path(__file__).resolve().parents[2]
def tetra(part,h,curve=20):
    original=ROOT/'mech'/(part+'.step')
    key=sha256(original.read_bytes()).hexdigest()[:14]
    loc=Path(os.environ.get('FEM_CACHE',Path.home()/'.cache/leaf-fem'))
    loc.mkdir(exist_ok=True,parents=True)
    file=loc/(f'{part}_{key}_{h}_{curve}.npz')
    if file.exists():
        a=np.load(file)
        return MeshTet(a['p'],a['t'])
    gmsh.initialize()
    try:
        for name,value in [('General.Terminal',0),('General.NumThreads',2),('Mesh.MeshSizeMax',h),('Mesh.MeshSizeMin',h*.50),('Mesh.MeshSizeFromCurvature',curve),('Mesh.Algorithm3D',1),('Mesh.Optimize',1),('Mesh.OptimizeThreshold',.33),('Mesh.ElementOrder',1),('Mesh.RandomFactor',1e-9)]:
            gmsh.option.setNumber(name,value)
        gmsh.open(str(original))
        assert len(gmsh.model.getEntities(3))==1
        gmsh.model.mesh.generate(3)
        idx,p,_=gmsh.model.mesh.getNodes()
        typ,_,tet=gmsh.model.mesh.getElements(3,-1)
        assert list(typ)==[4],typ
        mapping=np.full(idx.max()+np.uint64(1),-1,dtype=np.int32)
        mapping[idx]=np.arange(len(idx))
        t=mapping[tet[0].reshape(-1,4)].T.copy()
        p=p.reshape(-1,3).T.copy()
    finally:gmsh.finalize()
    assert t.min()==0 and len(np.unique(t))==p.shape[1]
    np.savez_compressed(file,p=p,t=t)
    return MeshTet(p,t)
if __name__=='__main__':
    for part,h in [('drive',1.25),('stand',3.),('carrier_centre',3.),('retainer',3.)]:
        m=tetra(part,h)
        print(part,m.nvertices,m.nelements,m.p.min(1),m.p.max(1),flush=True)
