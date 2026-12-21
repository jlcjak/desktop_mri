"""Superposition and contact stiffness check for the paired printed supports.
Uses the actual STEP-geometry compliance of an upright. Units N, mm. Influence
coefficients are average displacements in the directions of the applied forces.
The rod seats and the journal are each represented by 3 distributed unit loads.
"""
from elasticity import *
from scipy.linalg import block_diag
def flexibility(m):
    p=m.p.T
    held,_,_=contacts('stand',m)
    B,v,idx=blocks(m)
    K=stiffness(m.nvertices,B,v,idx,material(False))
    use=np.repeat(~held,3)
    A=K[use,:][:,use]
    offset=p-p.mean(0)
    modes=np.stack([np.broadcast_to(k,p.shape).ravel() for k in np.eye(3)]+[np.cross(k,offset).ravel() for k in np.eye(3)],axis=1)
    Q=np.linalg.qr(modes[use,:],mode='reduced')[0]
    mg=pyamg.smoothed_aggregation_solver(A.tobsr(blocksize=(3,3)),B=Q,symmetry='symmetric',max_coarse=85)
    pcm=mg.aspreconditioner()
    x,y,z=p.T
    area=(abs(z-8)<.001)
    patches=[area&(np.hypot(x-a,y-b)<6.01) for a,b in ties]
    # Through journal. Exclude the circular shoulder at its inner end.
    patches.append((abs(np.hypot(x,y)-12.25)<.01)&(z<5.81))
    W=np.zeros((len(p),3,15))
    for k,i in enumerate(patches):
        assert i.sum()>4
        W[i,:,3*k:3*k+3]=np.eye(3)/i.sum()
    W=W.reshape(-1,15)[use,:]
    C=np.empty((15,15))
    for i in range(15):
        f=W[:,i]
        u,e=cg(A,f,rtol=3e-7,maxiter=750,M=pcm)
        assert not e
        C[:,i]=u@W
    assert np.linalg.norm(C-C.T)/np.linalg.norm(C)<1.e-6
    C=.5*(C+C.T)
    assert np.linalg.eigvalsh(C)[0]>0
    return C
def paired(C,state='preloaded',pull=0.,hot=False,*,separation_N=13.):
    # Front is same support turned 180 deg about Y. Re-index holes in the same XYZ frame.
    T=np.kron(np.eye(5)[[1,0,3,2,4]],np.diag([-1,1,-1]))
    cf=T@C@T.T
    K=block_diag(np.linalg.inv(C),np.linalg.inv(cf))/(1.65 if hot else 1.)
    # Gap stiffness. M4 effective area 8.78 mm2, brass E=95 GPa, span 106.2 mm.
    # Series compliance of 98.2 mm of printed solids considered separately.
    kr=95000*8.78/106.2
    kp=410*np.pi*(6.**2-2.325**2)/98.2/(1.65 if hot else 1.)
    shear={'slipping':0.,'preloaded':27.,'no_slip':1000.}[state]
    S=np.kron(np.eye(4),np.diag([shear,shear,kr+kp]))
    a=np.arange(12);b=a+15
    for i,j,c in ((a,a,1),(b,b,1),(a,b,-1),(b,a,-1)):K[np.ix_(i,j)]+=S*c
    f=np.zeros((10,3))
    # 0.45 N journal load and 18 N assembly load (motor overhang biased rear).
    f[:4,1]=-2.625; f[5:9,1]=-1.875
    f[4,1]=f[9,1]=-.225
    # Deliberately put the entire maximum interface force on both end frames.
    f[:4,2]=-separation_N/4; f[5:9,2]=separation_N/4
    f[5:9,2]+=pull/4
    u=np.linalg.solve(K,f.ravel())
    rod=(S@(u[b]-u[a])).reshape(-1,3)
    d=u.reshape(-1,3)
    rear,front=d[[4,9]]
    rel=front-rear
    return dict(state=state,soft=hot,pull_N=pull,shear_N_mm=shear,k_brass=kr,k_compression=kp,
            rear_mm=rear.tolist(),front_mm=front.tolist(),differential_mm=rel.tolist(),
            mismatch_radial_mm=float(np.linalg.norm(rel[:2])),common_shift_mm=float(abs((front[2]+rear[2])*.5)),
            axial_change_mm=float(rel[2]),rod_shear_N=float(np.linalg.norm(rod[:,:2],axis=1).max()),
            rod_extra_N=float(abs(rod[:,2]).max()),force_balance=float(np.linalg.norm(K@u-f.ravel())))
def calculate():
    np.random.seed(123)
    r={}
    for h in [3.,1.9]:
        C=flexibility(tetra('stand',h))
        tests=[paired(C,state,f,hot) for state in ['preloaded','slipping','no_slip'] for f in [0.,1.,13.] for hot in [False,True]]
        r[str(h)]=dict(compliance=C.tolist(),tests=tests)
        for t in tests[:6]:
            print(h,t['pull_N'],t['soft'],*[round(t[k],5) for k in ['mismatch_radial_mm','common_shift_mm','axial_change_mm','rod_extra_N']],flush=True)
    (OUT/'paired-frame.json').write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':calculate()

