"""Simulate uniform, water-only line integrals and filtered backprojection. Run with numpy and Pillow."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import json,re
root=Path(__file__).parent
wells=json.loads(re.search(r'wells=(\[.*?\]\])', (root/'demo.html').read_text())[1])
def scan(n,blur,noise):
    rng=np.random.default_rng(42)
    d=20/n
    s=(np.arange(n)-(n-1)/2)*d
    f=np.fft.fftfreq(2*n,d)
    y,x=np.mgrid[0:480,0:480]
    x,y=(x-239.5)/24,(239.5-y)/24
    recon=np.zeros_like(x,dtype=complex)
    for t in np.arange(36)*np.pi/36:
        c,b=np.cos(t),np.sin(t)
        p=sum(2*np.sqrt(np.maximum(0,r*r-(s-X*c-Y*b)**2)) for X,Y,r in wells)
        data=np.fft.fft(p,2*n)*np.exp(-2*(np.pi*f*blur/2.355)**2)
        p=np.fft.ifft(data)[:n]+noise*4.8*(rng.normal(size=n)+1j*rng.normal(size=n))
        q=np.fft.ifft(np.fft.fft(p,2*n)*abs(f))[:n]
        recon+=np.interp(x*c+y*b,s,q,left=0,right=0)*np.pi/36
    return Image.fromarray(np.uint8(np.clip(abs(recon)*235,0,255))).convert('RGB')
im=Image.new('RGB',(1560,810),'#0c1825')
g=ImageDraw.Draw(im)
def label(x,y,msg,size,color='#f2f6fa',bold=False):
    font=ImageFont.truetype('NotoSans-'+('Bold' if bold else 'Regular')+'.ttf',size)
    g.text((x,y),msg,font=font,fill=color,anchor='lt')
mint='#66dfca'
label(40,28,'DESKTOP MRI    /    SIMULATED SCAN',20,mint,True)
label(40,68,'Three water channels seen end-on',42,bold=True)
label(1080,80,'36 views   ×   5°     /     20 mm field',23)
for i,(title,sub) in enumerate([('Sample geometry','Water diameters of 4.8, 3.3 and 2.3 mm'),('Ideal reconstruction','36 projections without added noise'),('With blur and noise','Illustrative settings, no measured data')]):
    left=40+500*i
    if i==0:
        panel=Image.new('RGB',(480,480),'#060e17')
        pg=ImageDraw.Draw(panel)
        for X,Y,r in [(0,0,7.8)]+wells:
            u,v=240+X*24,240-Y*24
            pg.ellipse((u-r*24,v-r*24,u+r*24,v+r*24),fill='#26384b' if X==0 else '#55d6e8',outline='#7992a8' if X==0 else '#aaeaff',width=2)
    else:
        panel=scan(160,0,0) if i==1 else scan(48,1.25,.04)
        panel.save(root/('ideal.png' if i==1 else 'simulated.png'))
    im.paste(panel,(left,148))
    g.rectangle((left+22,598,left+141,602),fill='white')
    label(left+154,591,'5 mm',17)
    label(left,653,title,27,bold=True)
    label(left,699,sub,20,'#bccddd')
g.line((40,744,1520,744),fill='#365064')
label(40,764,'Noise example    /    48 samples per view    •    1.25 mm Gaussian blur (FWHM)    •    noise SD of 4% of the largest channel’s peak per quadrature',19,mint)
im.save(root/'scan.png')
