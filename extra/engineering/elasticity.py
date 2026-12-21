"""Static FDM screening of SolidCraft STEP parts with linear tetrahedra.
Mesh units mm. Vertical build axis +Z, orthotropic engineering moduli in MPa.
No result is a rating or proof test. Stress at idealized constraints and small
contact patches varies with the mesh. See assumptions and sensitivity in the report.
"""
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import cg
import pyamg
import json,time,sys
from tetrahedra import tetra,ROOT
from magnet import geometry
OUT=Path(__file__).parent/'results'
D=json.loads((ROOT/'extra/design/dimensions.json').read_text())
ties=np.array(D['frame']['rod_holes'])
def material(solid=False):
    # Homogeneous engineering properties, not a coupon fit. Shear strains are engineering strains.
    e,t,g=(1050.,660.,262.) if solid else (703.,410.,156.)
    return np.linalg.inv(np.array([[1/e,-.33/e,-.26/e,0,0,0],[-.33/e,1/e,-.26/e,0,0,0],
        [-.26/e,-.26/e,1/t,0,0,0],[0,0,0,2.66/e,0,0],[0,0,0,0,1/g,0],[0,0,0,0,0,1/g]]))
def blocks(m):
    # Constant-strain tetrahedron. Local rows in order xx yy zz xy yz zx.
    x=m.p.T[m.t.T]
    a=x[:,1:,:]-x[:,:1,:]
    V=np.abs(np.linalg.det(a))/6
    assert min(V)>1e-10
    q=np.linalg.inv(a).transpose(0,2,1)
    g=np.concatenate([-q.sum(1,keepdims=True),q],axis=1)
    B=np.zeros((len(a),6,12))
    for k in range(3):B[:,k,k::3]=g[:,:,k]
    for k,(i,j) in enumerate([(0,1),(1,2),(2,0)]):
        B[:,3+k,i::3]=g[:,:,j]; B[:,3+k,j::3]=g[:,:,i]
    ids=(m.t.T[:,:,None]*3+np.arange(3,dtype=np.int32)).reshape(-1,12)
    return B,V,ids
def stiffness(n,B,V,ids,C):
    # N/mm. Split large meshes to limit the memory footprint.
    K=sparse.csr_matrix((n*3,n*3))
    for k in range(0,len(B),35000):
        s=slice(k,k+35000); j=ids[s]
        t=B[s].transpose(0,2,1)@(C@B[s])
        rows=np.repeat(j,12,axis=1);cols=np.tile(j,(1,12))
        K=K+sparse.coo_matrix(((V[s,None,None]*t).ravel(),(rows.ravel(),cols.ravel())),shape=K.shape).tocsr()
    return K
def wrench(load,pos,where,force,moment=(0,0,0),pivot=None):
    """Minimum squared nodal loads matching a resultant and a moment about a given point."""
    nodes=np.where(where)[0]
    if not len(nodes):raise ValueError('empty contact')
    point=pos[nodes].mean(0)
    dv=pos[nodes]-point
    moment=np.array(moment,dtype=float)
    if pivot is not None:moment+=np.cross(np.array(pivot)-point,force)
    df=np.array(force)/len(nodes)
    load[nodes]+=df
    if np.linalg.norm(moment)>1.e-9:
        J=dv.T@dv
        lam=np.linalg.pinv(np.trace(J)*np.eye(3)-J)@moment
        corr=np.cross(lam,dv)
        assert np.linalg.norm(np.cross(dv,corr).sum(0)-moment)<1e-6
        load[nodes]+=corr
def contacts(part,m):
    p=m.p.T;x,y,z=p.T; r=np.hypot(x,y)
    surf=np.zeros(len(p),dtype=bool)
    surf[m.boundary_nodes()]=True
    near=lambda a,b:abs(a-b)<.002
    ties_r=np.min(np.linalg.norm(p[:,None,:2]-ties,axis=2),axis=1)
    foot=(ties_r<6.02)&near(z,0)
    force=np.zeros_like(p)
    attr={}
    if part in ('carrier_end','carrier_centre','retainer'):
        # 4 annular support regions, clamped. Gravity along -Y.
        k=0 if part=='carrier_end' else 1
        data=np.load(OUT/'cube-force.npz')
        F=data['F_N'].sum(0)*1.45 # scales as Br^2. 1.45 x nominal magnetic loading
        T=data['T_Nm'].sum(0)*1450.
        pos,alpha,_=geometry()
        held=foot
        for i in range(k*16,k*16+16):
            c,s=np.cos(alpha[i]),np.sin(alpha[i]);a,b,_=pos[i]
            inner=np.maximum(abs((x-a)*c+(y-b)*s),abs((y-b)*c-(x-a)*s))<5.30
            if part=='retainer':
                # Overestimate cover flex by omitting support from the tray except at rod lands.
                # All 16 cubes assigned the peak absolute axial force simultaneously.
                zone=near(z,0)&(np.hypot(x-a,y-b)<5.35)
                wrench(force,p,zone,[0,0,np.max(abs(F[:,2]))])
            else:
                wrench(force,p,near(z,2.2)&inner,F[i]-[0,.074,0],T[i],(a,b,7.2))
        attr['at']=r>40
    elif part=='stand':
        # No restraint above the feet. 12 N self weight and 13 N lateral pull
        # at the rod height to bound a tilted assembly or cable force.
        held=near(y,-96)&(abs(abs(x)-78)<5.3)&(abs(z-14.25)<5.25)
        for a,b in ties:
            wrench(force,p,near(z,8)&(np.hypot(x-a,y-b)<6.01),[0,-3.,3.25])
        attr['at']=surf&(r<13)
    elif part=='motor_plate':
        held=foot
        for s in [-1,1]:
            wrench(force,p,near(z,0)&(np.hypot(x-s*17.5,y+8)<4.0),[0,s*34.3/35.-.3,0])
        attr['at']=surf&(r<12)
    elif part=='drive':
        # A single tooth carries the full 34.3 N mm. Load towards +Y.
        held=surf&(z>=1-.001)&(z<7.61)&(r<2.8)
        zone=surf&(z>67)&(z<70.65)&(x>3.)&(x<9.0)&(y<-1.0)
        wrench(force,p,zone,[0,34.3/6.5,0])
        attr['at']=surf&(z>68)
    elif part=='rotor':
        # The two journals support transverse reactions; balanced stationary
        # torque test between a jammed cup and one pin.
        held=surf&(r>11.76)&(((z>7)&(z<12.8))|((z>115.4)&(z<121.2)))
        zone=surf&(x>3.)&(x<10)&(z>.65)&(z<5.6)&(y>1.)&(np.hypot(x-6.5,y)<2.7)
        wrench(force,p,zone,[0,34.3/6.5,0])
        attr['at']=surf&(z<6.4)
    elif part=='bridge_sleeve':
        held=near(z,0)
        wrench(force,p,near(z,z.max()),[0,-1.,-20.])
        attr['at']=surf&(z>68)
    else:raise KeyError(part)
    assert held.sum()>=4 and np.linalg.norm(force)>0.
    return held,force,attr['at']
def solve(part,h,renderdata=False):
    m=tetra(part,h)
    held,f,at=contacts(part,m)
    B,v,idx=blocks(m)
    yld=part in ('rotor','drive','bridge_sleeve')
    C=material(yld)
    K=stiffness(m.nvertices,B,v,idx,C)
    use=np.repeat(~held,3)
    A=K[use,:][:,use]
    load=f.ravel()[use]
    a=m.p.T-m.p.T.mean(0)
    modes=np.stack([np.broadcast_to(k,a.shape).reshape(-1) for k in np.eye(3)]+[np.cross(k,a).reshape(-1) for k in np.eye(3)],axis=1)
    Q=np.linalg.qr(modes[use,:],mode='reduced')[0]
    # Smoothed aggregation, 6 rigid body candidates
    mg=pyamg.smoothed_aggregation_solver(A.tobsr(blocksize=(3,3)),B=Q,symmetry='symmetric',max_coarse=85)
    u=np.zeros(len(K.indptr)-1)
    history=[]
    sol,err=cg(A,load,rtol=1.e-7,maxiter=750,M=mg.aspreconditioner(),callback=lambda x: history.append(True))
    if err:raise ValueError((part,err))
    u[use]=sol
    res=K@u-f.ravel()
    err_norm=float(np.linalg.norm(res[use])/np.linalg.norm(load))
    assert err_norm<2.e-6
    stress=np.einsum('ij,tj->ti',C,np.einsum('tij,tj->ti',B,u[idx]))
    x,y,z,xy,yz,zx=stress.T
    eq=np.sqrt(.5*((x-y)**2+(y-z)**2+(z-x)**2)+3*(xy**2+yz**2+zx**2))
    perpendicular=np.sqrt(z*z+yz*yz+zx*zx)
    uv=u.reshape(-1,3)
    disp=np.linalg.norm(uv,axis=1)
    assert np.linalg.norm(np.sum(res.reshape(-1,3)[held],0)+np.sum(f,0))<.003
    if renderdata:
        folder=Path.home()/'.cache/leaf-fem'
        np.savez_compressed(folder/(part+'_solution.npz'),points=m.p,faces=m.facets[:,m.boundary_facets()],d=uv,stress=eq,elements=m.t,loads=f,held=held)
    q=lambda x:float(np.quantile(x,.995,weights=v,method='inverted_cdf'))
    info=dict(part=part,h_mm=h,mesh_mm3=float(v.sum()),nodes=int(m.nvertices),cells=int(m.nelements),
        clamped=int(held.sum()),loaded=int(np.sum(np.linalg.norm(f,axis=1)>0.)),reaction_N=np.sum(res.reshape(-1,3)[held],0).tolist(),
        resultant_N=f.sum(0).tolist(),E_xy_MPa=1050 if yld else 703,E_z_MPa=660 if yld else 410,
        deflection_mm=float(disp.max()),gauge_mm=float(disp[at].max()),gauge_x_mm=float(abs(uv[at,0]).max()),
        gauge_y_mm=float(abs(uv[at,1]).max()),gauge_z_mm=float(abs(uv[at,2]).max()),vonMises_P995_MPa=q(eq),
        peak_equiv_MPa=float(eq.max()),through_layer_P995_MPa=q(perpendicular),peak_through_MPa=float(perpendicular.max()),
        residual=err_norm,iters=len(history))
    print(part,h,m.nvertices,len(history),*[round(info[k],5) for k in ['gauge_mm','peak_equiv_MPa','peak_through_MPa','through_layer_P995_MPa']],flush=True)
    return info
cases={'drive':[1.25,.84],'stand':[3,1.9],'carrier_end':[3.,1.95],'carrier_centre':[3.,1.95],
       'motor_plate':[3.,1.9],'retainer':[2.3,1.48],'rotor':[2.,1.32],'bridge_sleeve':[2.1,1.3]}
if __name__=='__main__':
    args=sys.argv[1:] or list(cases)
    dest=OUT/'elasticity.json'
    sim=json.loads(dest.read_text()) if dest.exists() and sys.argv[1:] else {}
    np.random.seed(704)
    for name in args:
        t=time.time()
        a,b=cases[name]
        r=solve(name,a)
        s=solve(name,b,True)
        sim[name]=dict(coarse=r,fine=s,change_gauge_pct=round(100*(s['gauge_mm']-r['gauge_mm'])/s['gauge_mm'],2))
        dest.write_text(json.dumps(sim,indent=2)+'\n')
        print(' seconds',round(time.time()-t,2),flush=True)

