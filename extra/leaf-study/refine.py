"""Nonnegative smooth inversion of a single multi-angle spin-echo data set.
No field map, object template, masks, training examples or image inputs.
"""
from pathlib import Path
import sys, json, numpy as np
from scipy.ndimage import laplace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'console'))
from imaging import Grid,corrected_kspace
class Inverse:
    def __init__(self,g,tau):
        self.g,self.tau=g,tau
        self.x=np.arange(-12,13)*g.fov/25
        self.z=np.arange(-14,15)*g.fovz/29
        kx,ky,kz=g.coordinates(tau)
        y,x=np.meshgrid(self.x,self.x,indexing='ij')
        self.P=np.exp(-2j*np.pi*(kx.ravel()[:,None]*x.ravel()+ky.ravel()[:,None]*y.ravel())).astype('F')/25
        self.Z=np.exp(-2j*np.pi*kz[:,None]*self.z).astype('F')/np.sqrt(np.float32(29))
        self.H=self.P.conj().T.copy()
        self.W=self.Z.conj().T.copy()
        self.L=np.linalg.norm(self.P,2)**2*np.linalg.norm(self.Z,2)**2
    def A(self,x):
        return (self.Z@x.reshape(29,-1))@self.P.T
    def adj(self,y):
        return ((self.W@y)@self.H.T).real.reshape((29,25,25))
    def solve(self,k,alpha=2.,bias=.25,iters=48):
        if self.g.shape!=(16,15,13):raise ValueError("This experimental solver is for the overnight simulation only.")
        kc=corrected_kspace(k,self.g,self.tau).transpose(1,0,2).reshape(self.g.axial,-1).astype('F')
        step=np.float32(1/(self.L+12*alpha))
        x=np.zeros((29,25,25),dtype='f')
        q=x
        for j in range(iters):
            grad=self.adj(self.A(q)-kc)-np.float32(alpha)*laplace(q,mode='constant')
            new=np.maximum(q-step*(grad+np.float32(bias)),0.)
            q=new+np.float32(j/(j+3))*(new-x)
            x=new
        return x

if __name__=='__main__':
    d=np.load(Path(__file__).with_name('night.npz'))
    m=json.loads(str(d['meta']))
    solver=Inverse(Grid(**m['g']),m['tau'])
    np.savez_compressed(Path(__file__).with_name('refined.npz'),volume=solver.solve(d['sampled']),
        x_mm=solver.x,y_mm=solver.x,z_mm=solver.z,origin='Synthetic data only, arbitrary intensity units.')
