"""Shared printed page styling for the illustrated build and assembly sheets."""
from pathlib import Path
import os,math
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4,landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit,ImageReader

BASE=Path(__file__).resolve().parents[2]
FIG=BASE/'extra'/'media'
OUT=BASE/'extra'/'build'
OUT.mkdir(exist_ok=True)
FONT=Path(os.environ.get('NOTO_DIR','/usr/share/fonts/noto'))
for kind,source in (('regular','NotoSans-Regular.ttf'),('bold','NotoSans-Bold.ttf')):
    pdfmetrics.registerFont(TTFont(kind,str(FONT/source)))

INK='#142E2D'
DARK='#112D2A'
SOFT='#45625F'
MINT='#D9F0E7'
GREEN='#006C55'
CLAY='#B34213'
PEACH='#FBE8D9'
FOG='#F3F6F5'
LINE='#CDDBD7'
GOLD='#C99030'
WHITE='#FFFFFF'
BLUE='#2B67A5'
SKY='#DBE9F9'
HINT='#EAF0EE'
class Book:
    def __init__(self,path,title,w=A4[0],h=A4[1]):
        self.w,self.h=w,h
        self.c=c=canvas.Canvas(str(path),pagesize=(w,h),pageCompression=1)
        self.n=0
        self.path=path
        self.title=title
        c.setTitle(title)
        c.setAuthor("Desktop MRI")
        c.setLineCap(1)
        c.setLineJoin(1)
    def rect(self,x,y,w,h,fill=None,r=0,edge=None,lw=.6):
        c=self.c
        c.saveState()
        if fill:c.setFillColor(HexColor(fill))
        if edge:c.setStrokeColor(HexColor(edge));c.setLineWidth(lw)
        c.roundRect(x,self.h-y-h,w,h,r,fill=int(bool(fill)),stroke=int(bool(edge)))
        c.restoreState()
    def line(self,x,y,xx,yy,col=LINE,lw=1,dash=None):
        c=self.c
        c.saveState()
        c.setStrokeColor(HexColor(col));c.setLineWidth(lw)
        if dash:c.setDash(dash)
        c.line(x,self.h-y,xx,self.h-yy)
        c.restoreState()
    def dot(self,x,y,r,fill=GREEN,edge=None,lw=.65):
        c=self.c;c.saveState()
        if fill:c.setFillColor(HexColor(fill))
        if edge:c.setStrokeColor(HexColor(edge));c.setLineWidth(lw)
        c.circle(x,self.h-y,r,stroke=int(bool(edge)),fill=int(bool(fill)))
        c.restoreState()
    def text(self,x,y,s,size=10,col=INK,b=False,align='left',mw=None):
        c=self.c;face='bold' if b else 'regular'
        width=pdfmetrics.stringWidth(s,face,size)
        if mw and width>mw:
            size*=mw/width
            width=mw
        if align=='center':x-=width/2
        if align=='right':x-=width
        assert x>=-.75 and x+width<self.w+1,(self.n,x,width,s)
        assert 0<y<self.h,(self.n,y,s)
        c.setFillColor(HexColor(col));c.setFont(face,size)
        c.drawString(x,self.h-y,s)
        return x+width
    def para(self,x,y,w,s,size=9,col=SOFT,b=False,step=None):
        face='bold' if b else 'regular'
        step=step or size*1.43
        for line in simpleSplit(s,face,size,w):
            self.text(x,y,line,size,col,b)
            y+=step
        return y
    def image(self,x,y,w,h,path,pad=0):
        c=self.c;obj=ImageReader(str(path))
        a,b=obj.getSize()
        s=min((w-2*pad)/a,(h-2*pad)/b)
        x+=(w-s*a)*.5
        y+=(h-s*b)*.5
        c.drawImage(obj,x,self.h-y-s*b,s*a,s*b,mask='auto')
        return x,y,s
    def frame(self,section,title,desc=None,footer=None):
        self.n+=1
        c=self.c
        c.setLineCap(1);c.setLineJoin(1)
        self.text(33,34,self.title.upper(),9,GREEN,True)
        self.text(self.w-33,34,section.upper(),9,SOFT,True,'right')
        self.line(33,46,self.w-33,46)
        self.text(32,81,title,24,INK,True,mw=self.w-65)
        if desc:self.para(33,100,self.w-66,desc,9.3)
        self.line(33,self.h-43,self.w-33,self.h-43)
        self.text(33,self.h-24,footer or 'Prototype  /  Inanimate samples only',8,SOFT)
        self.text(self.w-33,self.h-24,str(self.n).zfill(2),9,GREEN,True,'right')
        c.bookmarkPage('p'+str(self.n))
        c.addOutlineEntry(title,'p'+str(self.n))
    def end(self):self.c.showPage()
    def save(self):self.c.save()
    def pointer(self,x,y,ex,ey,col=GREEN,lw=1.5,size=5):
        self.line(x,y,ex,ey,col,lw)
        phi=math.atan2(ey-y,ex-x)
        for t in (phi+.5,phi-.5):self.line(ex,ey,ex-size*math.cos(t),ey-size*math.sin(t),col,lw)
    def badge(self,x,y,num,col=GREEN):
        self.dot(x,y,9.3,col)
        self.text(x,y+3,str(num),8.7,WHITE,True,'center')
    def caution(self,x,y,w,title,body,h=60):
        self.rect(x,y,w,h,PEACH,6)
        self.text(x+13,y+18,title,10,CLAY,True)
        end=self.para(x+13,y+33,w-26,body,8.5,INK,step=12)
        assert end<=y+h+5, (self.n,title,end,y+h)
    def url(self,x,y,label,url,size=8.5,width=None):
        e=self.text(x,y,label,size,GREEN,True,mw=width)
        self.line(x,y+2,e,y+2,GREEN,.45)
        self.c.linkURL(url,(x,self.h-y-3,e,self.h-y+size),relative=0,thickness=0)

