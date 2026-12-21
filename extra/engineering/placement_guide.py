"""Print a visual pin map from the actual exported placement files."""
from book import *
from check_cpl import audit,sha
import csv,json
controller,c=audit('console')
plate,g=audit('gradient')
for summary in (controller,plate):
    assert summary['inputs']==json.loads((BASE/'extra/engineering/results/placement-audit.json').read_text())[summary['board']]['inputs']
def ident(k):
    return {'gJ1':'Plate J1'}.get(k,k)
c['gJ1']=g['J1']
def element(k):
    return {'J1':'A6','SW1':'1','SW2':'1'}.get(k,'1')
def drawpart(doc,ref,x,y,w,h,labels=False):
    data=c[ref]
    ps=data['pads']
    x0=min(min(z[2]-z[4]/2,z[6]-z[8]/2) for z in ps)
    x1=max(max(z[2]+z[4]/2,z[6]+z[8]/2) for z in ps)
    y0=min(min(z[3]-z[5]/2,z[7]-z[9]/2) for z in ps)
    y1=max(max(z[3]+z[5]/2,z[7]+z[9]/2) for z in ps)
    s=min(w/(x1-x0),h/(y1-y0))
    def cx(ix):return x+w/2+(ix-(x0+x1)/2)*s
    def cy(iy):return y+h/2+(iy-(y0+y1)/2)*s
    central=[cx(data['x']),cy(data['y'])]
    got=set()
    for z in ps:
        pin,net,xp,yp,bw,bh,xc,yc,cw,ch,func,off=z
        if pin in got:continue
        got.add(pin)
        hl=(pin==element(ref))
        X,Y=cx(xp),cy(yp)
        if pin.startswith('NP'):
            doc.dot(X,Y,s*bw/2,None,SOFT)
            doc.dot(cx(xc),cy(yc),s*cw/2,None,GREEN)
            continue
        doc.rect(X-s*bw/2,Y-s*bh/2,s*bw,s*bh,PEACH if hl else SKY,0,CLAY if hl else '#93B3D6',.4)
        doc.rect(cx(xc)-s*cw/2,cy(yc)-s*ch/2,s*cw,s*ch,None,0,CLAY if hl else GREEN,.87)
        if min(bw,bh)*s>=4.2 and labels:
            lab='K' if func=='K' else pin
            doc.text(X,Y+min(2.3,bh*s*.2),lab, min(6.6,bh*s*.63,bw*s*1.1/max(1,len(lab))),CLAY if hl else INK,True,'center')
        elif hl:doc.dot(X,Y,1.52,CLAY)
    if ref!='U3':
        doc.line(central[0]-2,central[1],central[0]+2,central[1],SOFT,.45)
        doc.line(central[0],central[1]-2,central[0],central[1]+2,SOFT,.45)
def legend(d,y):
    d.rect(34,y-7,14,7,SKY,0,'#93B3D6')
    d.text(55,y,'PCB land',8.4)
    d.rect(136,y-7,14,7,None,0,GREEN,.88)
    d.text(157,y,'Catalog land',8.4)
    d.rect(263,y-7,14,7,PEACH,0,CLAY)
    d.text(284,y,'Pin 1, diode K or USB A6',8.4)
    d.text(561,y,'Top view   /   +X right, +Y up',8.4,SOFT,True,'right')
def tile(d,k,x,y,w,h):
    data=c[k]
    d.rect(x,y,w,h,FOG,6)
    d.text(x+11,y+19,ident(k),11,INK,True)
    d.text(x+w-11,y+19,str(data['angle'])+'°',10,GREEN,True,'right')
    d.text(x+11,y+34,data['mpn'],8.1,SOFT,mw=w-21)
    drawpart(d,k,x+10,y+47,w-20,h-93,True)
    q=next(p for p in data['pads'] if p[0]==element(k))
    loc='A6' if k=='J1' else 'K' if q[10]=='K' else '1'
    net=q[1].removeprefix('/')
    d.text(x+11,y+h-25,loc+'   '+net,8.6,CLAY,True,mw=w-22)
    d.text(x+11,y+h-11,'X %.3f    Y %.3f'%(data['x'],-data['y']),7.7,SOFT,mw=w-18)
def draw():
    d=Book(OUT/'placement-guide.pdf','Desktop MRI   /   Assembly check')
    pages=[
        ('Connectors','Sockets and cable direction',
        'Use the numbered contacts when reviewing the fab overlay. Confirm the USB opening faces right, the DC jack faces left and the screw terminal accepts the coil wires from the top edge.',
        ['J1','J2','J3','J4','J5','J6','J7','gJ1','Y1']),
        ('Integrated circuits','Power and signal chain',
        'Each drawing uses its own scale. Compare the package mark against the highlighted terminal, especially the small three-pin and five-pin devices.',
        ['U1','U2','U3','U4','U5','U6','U7','U8','U9']),
        ('Switching and protection','Drivers, clamps and power protection',
        'Compare both the pin index and the orientation of asymmetric packages. Q1 is a P-channel device. Q2, Q3 and Q4 are N-channel devices.',
        ['U10','Q1','Q2','Q3','Q4','D1','D2','D3','D4']),
        ('Polarity and switches','Final placement checks',
        'Match each diode stripe to K. The upper pads on each pushbutton are a connected pair. The bottom pair goes to ground.',
        ['D5','D6','D7','F1','SW1','SW2'])]
    for j,(sect,title,desc,refs) in enumerate(pages):
        d.frame(sect,title,desc,'Candidate placements   /   Factory preview required before release')
        legend(d,145)
        for i,k in enumerate(refs):
            tile(d,k,33+(i%3)*179.5,163+(i//3)*207,169.5,197)
        if j==3:
            d.caution(33,587,528,'Release depends on the fab preview',
              'Require every fitted part, including all through-hole connectors. A catalog origin can differ from the production library. Check pin 1, rotation, polarity, holes, connector openings and the soldering process for both designs. Never apply the corrections a second time.',76)
            d.text(34,692,'Verified against the saved placement files',11,INK,True)
            for i,rec in enumerate((controller,plate)):
                name=rec['board']+'-CPL.csv'
                d.text(34,712+19*i,name,8.3,SOFT,True)
                d.text(133,712+19*i,rec['inputs'][name],7.8,INK,mw=425)
            d.text(34,764,'Coordinates in millimetres. Positive angles are counterclockwise. Illustrations are enlarged.',8,SOFT)
        d.end()
    d.save()
    print(d.path)
if __name__=='__main__':draw()

