"""Synthetic plant and water phantoms. Positions in mm in the rotating frame.
+x width, +y thickness, +z long axis. The illustrative densities are deliberately
separable at low resolution. No biological data or measured relaxation times.
"""
import numpy as np
def clip(x):
    return np.clip(x,0.,1.)
def outline(z):
    p=clip((z+8.50)/18.20)
    # A short petiole, a slightly heart-shaped heel and a pointed tip.
    s=np.maximum(0.,np.sin(np.pi*p))
    lamina=5.84*s**.665*(.94+.28*p)
    stem=.94*np.sqrt(clip((z+10.65)/.81))*clip((9.70-z)/1.80)
    w=np.maximum(stem,lamina)
    w*=1+.017*np.sin(2.6*z+.1)+.0125*np.sin(4.4*z)
    mid=.58*np.sin(z*.278+.22)-.22*np.sin(z*.51+.20)
    return mid,np.where((z<-10.65)|(z>9.7),0.,w),p
def surface(x,z):
    centre,width,u=outline(z)
    p=x-centre
    # Small asymmetry between margins. Kept in both volume and optical rendering.
    radius=width*(1+.024*np.sign(p)*np.sin(z*1.53))
    a=abs(p);r=a/(radius+1e-10)
    r0=np.minimum(1.,r)
    n=clip(1-r0*r0)**.68
    dome=np.maximum(0.,np.sin(np.pi*u))**.81
    thickness=n*(.81+2.71*dome)*np.sqrt(clip((z+10.65)/.84))*np.sqrt(clip((9.7-z)/1.9))
    stem=np.exp(-(p/(.67-.32*u))**2)
    main=np.zeros_like(n)
    small=np.zeros_like(n)
    for i,base in enumerate([-7.35,-4.41,-1.54,1.51,4.36,6.86]):
        q=z-base-(.36+.043*i)*a-.075*a*a-np.where(p<0,.45,0.)
        gate=clip((a-.12)*2)*clip((1.03-r0)*3)
        main=np.maximum(main,np.exp(-(q/(.37+.08*r0))**2)*gate)
        for j in [1.50,3.54]:
            side=(a-j)*1.33
            small=np.maximum(small,np.exp(-((q-side)/.138)**2)*gate*clip(3*(a-j))*clip(3.-side*1.35))
    ribs=np.maximum.reduce([stem,main*.83,small*.39])
    mid=.63*np.sin(z*.351-.96)+.030*p*p+.071*p*np.sin(z*.35)+1.85*u**7-.39*stem
    upper=mid+thickness*(.93+.087*ribs-.03*np.cos(1.7*p-.3*z))
    lower=mid-thickness*(.88+.090*stem+.054*main)
    return upper,lower,ribs,stem,r0,main,small
def leaf(x,y,z):
    top,bot,ribs,trunk,r0,main,minor=surface(x,z)
    q=(2*y-top-bot)/np.maximum(.0001,top-bot)
    live=(q>=-1)&(q<=1)&(top-bot>.0001)
    # Six pairs of richer vascular branches and a water-rich rib over mesophyll.
    vascular=np.maximum(trunk*np.exp(-((q+.022)/.56)**2),
                        (.84*main+.14*minor)*np.exp(-((q-.11)/.34)**2))
    gel=.32+.32*vascular+.052*(1-r0)+.084*np.maximum(q,0)+.055*ribs
    water=np.where(live,gel+.19*np.exp(-((abs(q)-.84)/.12)**2)+.18*vascular,0.)
    return water,.625-.21*vascular,.031+.08*vascular
def phantom(x,y,z,name):
    if name=='leaf':return leaf(x,y,z)
    if name=='water':
        # Ideal sealed cylindrical test slug, does not assume the cone of a specific tube.
        inside=(x*x+y*y<4.64**2)&(abs(z)<7.40)
    elif name=='tube':
        # Illustrative 1.5 mL filled microtube, not a particular vendor's drawing.
        # Wet length 31.0 mm, 16.2 mm cylinder, 14.8 mm frustum.
        # Positive Z is the cap-facing end. No trapped air or free liquid surface.
        radius=.75+(4.64-.75)*np.clip((z+15.5)/14.8,0.,1.)
        inside=(x*x+y*y<radius*radius)&(abs(z)<15.5)
    elif name=='double':
        inside=(((x+2.85)**2+(y-.61)**2<2.71**2)&(abs(z+1.4)<6.2)) | (
                ((x-3.1)**2+(y+.6)**2<2.13**2)&(abs(z-2.95)<5.4))
    else:raise KeyError(name)
    # Undoped water. Take the slow end of the approximate 2-3 s ambient range.
    # Measure the actual specimen. No chemical additives are assumed.
    return inside.astype(float),np.broadcast_to(3.0,inside.shape),np.broadcast_to(.35,inside.shape)
def specimen(name='leaf',pitch=.39):
    lim=np.ceil(np.array([7.5,6.5,16. if name=='tube'else 11.])/pitch).astype(int)
    a=[np.arange(-n,n+1)*pitch for n in lim]
    x,y,z=np.meshgrid(*a,indexing='ij')
    q,t1,t2=phantom(x,y,z,name)
    ok=q>0.
    return np.stack((x[ok],y[ok],z[ok]),1),q[ok]*pitch**3/1000.,t1[ok],t2[ok]
