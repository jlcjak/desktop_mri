"""Print at actual size. Geometry from dimensions.json and the pole audit."""
from book import *
import csv,json
from polarity import rings,dims
import numpy as np
from math import sin,cos,radians
e=BASE/'extra'/'engineering'/'results'
with (e/'pole-map.csv').open()as f:table=list(csv.DictReader(f))
pol=json.loads((e/'polarity.json').read_text())
board=dims['base']
def scale(d,x,y,dist=100,cc=INK):
    d.line(x,y,x+dist*mm,y,cc,.8)
    for k in range(0,dist+1,5):
        d.line(x+k*mm,y-(6 if k%10==0 else 3),x+k*mm,y,cc,.7)
    d.text(x+dist*mm/2,y+12,f'{dist} mm   /   print at 100%',8.5,cc,True,'center')
def cross(d,x,y,r=3):
    d.line(x-r*mm,y,x+r*mm,y,INK,.42)
    d.line(x,y-r*mm,x,y+r*mm,INK,.42)
def check():
    q=rings()
    assert len(table)==len(q)==64
    for m,t in zip(q,table):
        assert np.allclose(m[:,3],[float(t[k])for k in 'xyz'],atol=6.e-5)
        ang=radians(float(t['N_deg_CCW_from_right']))
        assert np.allclose(m[:,0],[cos(ang),sin(ang),0])
    assert board['width']==210 and board['length']==360
def plywood():
    W,H=landscape(A4)
    d=Book(OUT/'base-template.pdf','Desktop MRI   /   Base template',W,H)
    # Landscape tile 1 = [-180,+5], tile 2 = [-5,+180], referenced to the
    # 360 x 210 workpiece. Both yield a 10 mm overlap with common crosshairs.
    for i,origin in enumerate((-180,-5)):
        def X(x):return W/2+x*mm
        def Z(z):return (12.5+z-origin)*mm
        def loc(x,z):return X(x),Z(z)
        def edge(x,z,x1,z1,col=INK,width=.72,dash=None):
            d.line(*loc(x,z),*loc(x1,z1),col,width,dash)
        def note(x,z,msg,size=8.5,b=False,col=SOFT,align='left',mw=None):
            d.text(*loc(x,z),msg,size,col,b,align,mw)
        edge(-105,origin,-105,origin+185)
        edge(105,origin,105,origin+185)
        z=-180 if i==0 else 180
        edge(-105,z,105,z)
        edge(0,origin,0,origin+185,LINE,.55,[5,3])
        edge(-105,0,105,0,SOFT,.54,[4,2])
        for x in (-94,0,94):
            d.dot(*loc(x,0),2.6*mm,None,SOFT,.6)
            cross(d,*loc(x,0),3.7)
            note(x,(-5 if i==0 else 8),'REGISTER',6.3,True,SOFT,'center')
        def hole(x,z,diameter,counter=False):
            if not origin<z<origin+185:return
            u,v=loc(x,z)
            if counter:
                d.dot(u,v,board['controller_counterbore_d']*.5*mm,None,CLAY,.8)
            d.dot(u,v,diameter*.5*mm,None,GREEN,.95)
            cross(d,u,v,r=4.5 if counter else 3)
            left=(x>0 or x==-66)
            note(x+(-7 if left else 7),z+1.,('T'if counter else 'P')+f'    {x:+g}   {z:+g}',7.3,True,CLAY if counter else GREEN,'right'if left else 'left')
        for x,z in board['pilot_xz']:hole(x,z,board['pilot_d'])
        for x,z in board['controller_xz']:hole(x,z,board['controller_d'],True)
        d.text(27,51,'0'+str(i+1),21,GREEN,True)
        d.text(27,70,'OF 02',8,SOFT,True)
        d.text(27,105,'A4',10,INK,True)
        d.text(27,120,'Landscape',7,SOFT)
        d.text(27,136,'Actual size',7,SOFT)
        d.text(27,151,'No scaling',7,SOFT)
        # One vertical scale verifies independent printer axes.
        x=X(119)
        y=Z(origin+53)
        d.line(x,y,x,y+100*mm)
        for k in range(11):d.line(x,y+k*10*mm,x+6,y+k*10*mm,INK,.6)
        d.text(x,y-9,'100 mm',8,SOFT,True,'center')
        d.text(x,y+100*mm+15,'CHECK',8,SOFT,True,'center')
        y0=(-165 if i==0 else 22)
        note(-96,y0,'MOTOR END' if not i else 'SAMPLE END',16,True,INK)
        note(96,y0,'TOP VIEW     /     210 × 360 × 12 mm',9.4,True,GREEN,'right')
        if not i:
            note(-96,-151,'Join the sheets on the three registration marks before drilling.',11,True)
            note(-96,-143,'Trim one inside edge at the dashed centreline. Match all three marks and verify both 100 mm scales.')
            note(-96,-136,'Both side rails must line up with the long edges of the plywood. The cap faces the bottom of this drawing.')
            note(-96,-121,'P    6 pilot holes',10,True,GREEN)
            note(-96,-113,'Drill Ø2.2 mm from above, 9.5 mm deep. Check on a scrap of the same ply before installing the brass screws.')
            note(-96,-105,'Use a physical stop. Check the actual screw length and head seating to avoid piercing the underside.')
            note(-96,-90,'T    4 mounting holes',10,True,CLAY)
            note(-96,-82,'Drill Ø3.7 mm through, then counterbore Ø10 mm from the underside, 5.6 mm deep for the nylon nut.')
            note(-96,-74,'Coordinates beside each centre are X, Z in mm from the middle of the base. X runs right and Z runs down.')
            scale(d,X(-50),Z(-25))
        else:
            note(-96,54,'Bring the empty frame to the marked board and confirm each hole centre before drilling.',9.2,True,INK)
            note(-96,62,'Do all cutting and drilling well clear of the magnets. Remove this paper and the chips before assembly.')
            note(0,106,'CONTROLLER AREA',9.5,True,SOFT,'center')
            note(0,114,'Outer circles mark counterbores underneath.',8.8,False,SOFT,'center')
            scale(d,X(-41),Z(135))
            note(0,175,'Front edge   /   stand facing this side to see the cap',8.4,True,INK,'center')
        d.end()
    d.save()
    print(d.path)
def traydraw():
    d=Book(OUT/'pole-template.pdf','Desktop MRI   /   Polarity template')
    for j in range(4):
        end=j in (0,3)
        info=pol['stages'][j]
        assert info['index']==j+1
        d.frame('Tray '+str(j+1)+' of 4',('End tray' if end else 'Inner tray')+'   /   '+('rear' if j<2 else 'front')+' half',
            'Look into the pockets from the cap side. Each arrow points at the north face of that cube. Mark the lid side and the top before fitting the tray to the rods.',
            'Full size   /   Print at 100% and check the scale   /   Slots numbered counterclockwise')
        cx=d.w/2;cy=359
        def x(t):return cx+t*mm
        def y(t):return cy-t*mm
        d.dot(cx,cy,70*mm,FOG,INK,1)
        d.dot(cx,cy,39*mm,WHITE,INK,.9)
        d.dot(cx,cy,info['radius_mm']*mm,None,LINE,.5)
        # 104 mm for the upper pair, 107 mm for the lower. The two
        # vertical rod rows do not prevent turning the plate face for face.
        for u,v in dims['frame']['rod_holes']:
            d.dot(x(u),y(v),dims['frame']['hole']*.5*mm,WHITE,SOFT,.75)
            cross(d,x(u),y(v),1.9)
        d.text(cx,y(74),'TOP     /     104 mm hole spacing',8.5,GREEN,True,'center')
        d.text(cx,y(-76),'BOTTOM     /     107 mm hole spacing',8.5,SOFT,True,'center')
        for z in table[j*16:j*16+16]:
            t=radians(float(z['N_deg_CCW_from_right']))
            a=radians(float(z['slot_angle_deg']))
            px=x(float(z['x']));py=y(float(z['y']))
            side=dims['rings']['pocket']*mm
            c=d.c
            c.saveState()
            c.translate(px,d.h-py)
            c.rotate(math.degrees(t))
            c.setFillColor(HexColor(WHITE));c.setStrokeColor(HexColor(INK));c.setLineWidth(.9)
            c.rect(-side/2,-side/2,side,side,fill=1,stroke=1)
            c.setFillColor(HexColor('#F4BC9D'))
            c.rect(side/2-5,-side/2+.5,4.5,side-1,stroke=0,fill=1)
            c.restoreState()
            d.pointer(px-8.8*cos(t),py+8.8*sin(t),px+10.1*cos(t),py-10.1*sin(t),CLAY,1.95,6.6)
            # Numbers sit inside the clear opening to avoid rod and pole overlap.
            tx=x(34.1*cos(a));ty=y(34.1*sin(a))
            d.dot(tx,ty,9.3,HINT)
            d.text(tx,ty+2.6,z['slot'].zfill(2),7.8,INK,True,'center')
        d.text(cx,cy-43,'LID FACES YOU',10.5,GREEN,True,'center')
        d.text(cx,cy-15,'0'+str(j+1),22,INK,True,'center')
        d.text(cx,cy+4,'R %.2f mm'%info['radius_mm'],9,SOFT,True,'center')
        d.pointer(cx-22,cy+21,cx+22,cy+21,GREEN,1.2,5)
        d.text(cx,cy+39,'Field points right',8.4,GREEN,True,'center')
        d.text(cx,cy+52,'Slot 01 is at 3 o’clock',7.9,SOFT,False,'center')
        d.rect(34,597,527,67,MINT,6)
        d.text(47,616,'Signed field check',10.5,GREEN,True)
        d.para(47,632,498,'Probe at the bore centre in this tray’s magnet plane. Alone, expect about +%.2f mT for the modeled lot. At the final sample centre the first %s +%.2f mT.'%(info['isolated_signed_mT'],('tray contributes' if j==0 else str(j+1)+' trays together contribute'),info['accumulated_signed_at_z0_mT']),9,INK)
        d.para(34,684,526,'Calibrate the meter’s sign on a known pole first. Field varies with magnet grade. Confirm every pole individually. A single centre measurement cannot detect every wrong cube. Keep the ring supported and all loose magnets away.',8.8)
        scale(d,cx-50*mm,756)
        d.end()
    d.save()
    print(d.path)
if __name__=='__main__':check();plywood();traydraw()

