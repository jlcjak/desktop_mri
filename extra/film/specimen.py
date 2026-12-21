from leaf import leaf,D
import numpy as np
from scipy import ndimage as nd
from PIL import Image
y,x=np.mgrid[0:800,0:1200].astype('f')
x=(x-600)/45;y=(y-400)/45
a,b,v,mid,l,u=leaf(x,y)
rng=np.random.default_rng(108)
noise=rng.normal(size=x.shape)
z=(a+b)*.5+(a-b)*.5*(1-.067*v)
z+=.0013*noise+.035*nd.gaussian_filter(noise,4)
dy,dx=np.gradient(z*45)
N=np.sqrt(1+dx**2+dy**2)
nl=np.maximum(0,(.59*dy+.44*dx+.68)/N)
gloss=np.maximum(0,(.32*dy+.237*dx+.917)/N)**32
fog=nd.gaussian_filter(noise,12)
green=np.stack([.135+.15*u+.27*v+.09*mid,.415+.122*u+.166*v,.245-.10*u+.017*v],-1)
green=green*(.55+.6*nl+.46*fog+.038*noise+.075*(l>.91))[...,None]
green+=np.array([.78,.91,1.])[None,None,:]*(gloss*.155+.14*(1-1/N)**2)[...,None]
green+=np.clip((l-.95)*12,0,.7)[...,None]*[.33,.16,.03]
im=np.dstack((green,(l<1)*1.))
Image.fromarray(np.uint8(255*np.clip(im,0,1))).resize((568,333),Image.Resampling.LANCZOS).save(D+'botanical.png')
