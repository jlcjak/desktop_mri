from scipy import ndimage as nd
import numpy as np
from PIL import Image
D='/tmp/reel/'
v=np.load(D+'reconstruction.npy').astype('f')
v=nd.zoom(np.pad(v,((0,0),(0,0),(1,1))), (1.25,1.25,8),order=3)
for i in range(90):
 theta=i*np.pi/90-.2*np.sin(2*i*np.pi/90)
 c,s=np.cos(theta),np.sin(theta)
 mat=np.array([[c,-s,0],[s,c,0],[0,0,1]])
 center=(np.array(v.shape)-1)*.5
 a=nd.affine_transform(v,mat,offset=center-mat@center,order=1)
 mass=np.clip(a-.062,0,1)
 for k,q in [(i,mass),(i+90,mass[::-1,::-1])]:
  opacity=q*.115
  depth=np.exp(-np.cumsum(opacity,axis=0))
  light=(q**.8*depth*opacity).sum(0)*1.12+.35*q.max(0)
  light+=.34*(light-nd.gaussian_filter(light,1.3))
  im=np.maximum(light,0)[...,None]**1.05*[.9,1,1.035]
  Image.fromarray(np.uint8(np.clip(im,0,1)*255)).resize((680,420),Image.Resampling.BICUBIC).save(D+'orbit%03d.png'%k)
