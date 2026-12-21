from leaf import leaf,D
import numpy as np
from scipy import ndimage as nd
from PIL import Image
# Orthographic view at a shallow elevation using the two surfaces of the phantom.
y,x=np.mgrid[-8:8:800j,-13:13:1040j].astype('f')
a,b,v,m,l,u=leaf(x,y)
c,s=np.cos(.22),np.sin(.22)
z,yv=np.mgrid[0:480,0:1040]
depth=np.full(z.shape,-50.,'f')
ix=np.broadcast_to(np.arange(1040),a.shape)
a,b=[(a+b)*.5+(q-(a+b)*.5)*np.minimum(1,np.maximum(0,(11.6-x)/.9)**.6) for q in (a,b)]
for f in np.linspace(0,1,25):
 level=a*f+b*(1-f)
 row=(240-40*(c*level-s*y)).astype(int)
 ok=(l<1)&(row>=0)&(row<480)
 np.maximum.at(depth,(row[ok],ix[ok]),(s*level+c*y)[ok])
depth=nd.maximum_filter(depth,(3,1))
mask=nd.binary_fill_holes(depth>-20)
depth=nd.gaussian_filter(np.maximum(depth,-7),2)
dz,dx=np.gradient(depth*40)
N=np.sqrt(1+dx**2+dz**2)
nl=np.maximum(0,(.72*dz+.33*dx+.62)/N)
gloss=np.maximum(0,(.46*dz+.17*dx+.87)/N)**25
y=depth*c-(240-z)/40*s
x=(yv-520)/40
a,b,v,m,l,u=leaf(x,y)
noise=np.random.default_rng(42).standard_normal(z.shape)
green=np.stack([.135+.15*u+.27*v+.09*m,.415+.122*u+.166*v,.245-.10*u+.017*v],-1)
green=green*(.44+.66*nl+.04*noise+.23*np.exp(-((l-1)/.07)**2))[...,None]
green+=(gloss*.155+.14*(1-1/N)**2)[...,None]*[.78,.91,1.]
green+=np.exp(-((l-1)/.042)**2)[...,None]*[.13,.065,.01]
out=Image.fromarray(np.uint8(255*np.clip(np.dstack((green,mask)),0,1))).resize((520,240),Image.Resampling.LANCZOS)
out.save(D+'edge.png')
