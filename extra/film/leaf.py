import numpy as np
from scipy import ndimage as nd
from PIL import Image
D='/tmp/reel/'
def leaf(x,y):
 u=np.clip((x+10.2)/21.8,0,1)
 y=y-.6*np.sin(x*.29)
 v=abs(y)
 stem=.82*np.clip((x+12)*4,0,1)*np.clip((1-u)*3,0,1)
 w=np.maximum(stem,6.42*(np.abs(np.sin(np.pi*u))**.78)*(1.02+.48*(u-.5)))
 w*=1+.017*np.sin(x*2.7+.3*y)+.012*np.cos(5*x+y)
 l=v/(w+.00001)
 r=np.maximum(0,1-l**2)**.57
 # curved ribs, tapered as they reach the margin
 veins=np.zeros_like(l)
 for i in range(7):
  p=x-(-8.+2.45*i)-.48*v-.104*v**2-.35*(y<0)
  veins=np.maximum(veins,np.exp(-(p/(.29+.12*l))**2)*np.clip((1-l)*2.1,0,1))
  for j in [1.65,3.55]:
   veins=np.maximum(veins,.43*np.exp(-((p-(v-j)*1.24)/.16)**2)*np.clip((v-j)*2,0,1)*np.clip(2.4-(v-j)*1.4,0,1)*np.clip((1-l)*2,0,1))
 mid=np.exp(-(y/(.45-.24*u))**2)
 ridge=np.maximum(mid,veins*.7)
 h=r*(.71+1.68*np.abs(np.sin(u*np.pi))**.72)
 m=.36*np.sin(.32*x)+.12*y+.025*y*y+.56*u**6-.55*np.exp(-.4*y*y)
 return m+h*(1+.115*ridge),m-h*.82,ridge,mid,l,u
def surface():
 y,x=np.mgrid[0:400,0:600].astype('f')
 x=(x-300)/22.5;y=(y-200)/22.5
 a,b,v,mid,l,u=leaf(x,y)
 rng=np.random.default_rng(72)
 noise=rng.normal(size=x.shape)
 a+=.004*noise+.067*nd.gaussian_filter(noise,3)
 dy,dx=np.gradient(a*22.5)
 N=np.sqrt(1+dx**2+dy**2)
 luma=np.maximum(0,(.72*dy+.41*dx+.62)/N)
 gloss=np.maximum(0,(.38*dy+.21*dx+.9)/N)**27
 fog=nd.gaussian_filter(noise,6)
 green=np.stack([.12+.24*u+.36*v+.07*mid,.54+.20*u+.23*v,.28-.15*u+.02*v],-1)
 green=green*(.55+.47*luma+.12*fog+.026*noise+.18*(l>.91))[...,None]
 green+=np.array([.74,.94,1.])[None,None,:]*(gloss*.34+.17*(1-1/N)**2)[...,None]
 green+=np.clip((l-.95)*12,0,.7)[...,None]*[.68,.37,.075]
 im=np.dstack((green,(l<1)*1.))
 out=Image.fromarray(np.uint8(255*np.clip(im,0,1)))
 out=out.resize((600,338),Image.Resampling.LANCZOS)
 out.save(D+'leaf.png')
def reconstruct():
 # longitudinal coordinate corresponds to the shaft, sampled in 1 mm slabs
 z,y=np.mgrid[-8:8:128j,-8:8:128j].astype('f')
 coord=(np.arange(64)-31.5)*.25
 Y,Z=np.meshgrid(coord,coord)
 f=np.fft.fftfreq(128,.25)
 ramp=np.abs(f)*np.exp(-2*np.pi**2*.16**2*f*f)
 stack=[]
 for i in range(24):
  truth=np.zeros_like(y)
  for off in np.arange(.0625,1,.125):
   a,b,v,m,l,u=leaf(i-12+off,y)
   truth+=((z>=b)&(z<a))*(.39+.70*v+.10*m+.17*(l>.88))/8
  sl=np.zeros_like(Y)
  for deg in range(0,180,5):
   p=nd.rotate(truth,deg,order=1,reshape=False).sum(0).reshape(64,2).mean(1)*.126
   filt=np.fft.ifft(np.fft.fft(p,128)*ramp).real[:64]
   ang=np.deg2rad(deg)
   sl+=np.interp(Y*np.cos(ang)+Z*np.sin(ang),coord,filt,left=0,right=0)*np.pi/36
  stack.append(sl)
 vol=np.stack(stack,-1)
 np.save(D+'reconstruction.npy',vol)
 # emissive volume viewed through the thickness
 vol=nd.zoom(np.pad(vol,((0,0),(0,0),(1,1))), (1,4.75,22.5),order=3)
 vol=nd.rotate(vol,-7,axes=(0,1),order=1,reshape=False)
 mass=np.clip(vol-.062,0,1)
 light=.39*mass.max(0)+.72*(1-np.exp(-np.sum(mass**2,axis=0)*.24))
 light=light+.18*(light-nd.gaussian_filter(light,3))
 im=np.stack([light**2*1.14,light*1.09,np.maximum(light,0)**.8*1.16],axis=-1)
 Image.fromarray(np.uint8(np.clip(im,0,1)*255)).resize((585,304)).save(D+'mri.png')
if __name__=='__main__':surface();reconstruct()
