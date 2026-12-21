import numpy as np
from scipy import ndimage as nd
from PIL import Image
D='/tmp/reel/'
vol=np.load(D+'reconstruction.npy')
vol=nd.zoom(np.pad(vol,((0,0),(0,0),(1,1))), (1.7,1.7,8),order=3)
for i in range(49):
 theta=np.deg2rad(1.45+52*np.sin(np.pi*i/48)**2)
 c,s=np.cos(theta),np.sin(theta)
 mat=np.array([[c,-s,0],[s,c,0],[0,0,1]])
 center=(np.array(vol.shape)-1)*.5
 a=nd.affine_transform(vol,mat,offset=center-mat@center,order=1)
 mass=np.clip(a-.062,0,1)
 light=.39*mass.max(0)+.72*(1-np.exp(-np.sum(mass**2,axis=0)*.17/1.7))
 light=light+.18*(light-nd.gaussian_filter(light,1.1))
 im=np.stack([light**2*1.14,light*1.09,np.maximum(light,0)**.8*1.16],axis=-1)
 Image.fromarray(np.uint8(np.clip(im,0,1)*255)).resize((585,360),Image.Resampling.BICUBIC).save(D+'vol%02d.png'%i)
