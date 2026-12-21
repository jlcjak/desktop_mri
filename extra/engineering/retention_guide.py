"""Fitting and engineering note for the removable specimen key."""
from book import *
import json
d=json.loads((BASE/'extra/engineering/results/retention.json').read_text())
m=d['measurements']
u=Book(OUT/'retention.pdf','Desktop MRI   /   Rotary fit')
B='#1E6660';C='#6BAE9C';P='#F0C893';O='#AC3A0D';G='#8C9C95'
W=u.w-66
R=u.w-33
def frame(sec,title,s):
    u.frame(sec,title,s,'Prototype    /    Dry test before inserting any magnets    /    Dimensions in mm')
def note(x,y,k,title,s,maxy,w=W):
    u.badge(x+10,y-3,k)
    u.text(x+29,y,title,11,INK,True,mw=w-29)
    y1=u.para(x+29,y+16,w-29,s,9.12,SOFT,step=12.8)
    assert y1<=maxy,(u.n,title,y1,maxy)
def label(x,y,k,title):
    u.rect(x,y-8,11,8,k,1)
    u.text(x+16,y,title,8,INK,True)
def title(y,s):u.text(33,y,s,13,INK,True)
def field(x,y,label,w):
    u.text(x,y,label,7.8,SOFT,True,mw=w)
    u.line(x,y+21,x+w,y+21,SOFT,.65)
def cap(x,y,scale,tilt=0,shim=False):
    for r,col in ((15,B),(12.025,WHITE),(11.8,C),(10.2,WHITE),(9.75,P),(7.9,WHITE)):
        u.dot(x,y,r*scale,col)
    for i in range(18):
        t=math.radians(20*i+tilt)
        u.dot(x+16.04*scale*math.cos(t),y-16.04*scale*math.sin(t),1.85*scale,FOG)
    t=math.radians(tilt)
    a=math.cos(t);h=math.sin(t)
    def p(i,j):return x+scale*(a*i-h*j),y-scale*(a*j+h*i)
    u.line(*p(-9.78,0),*p(9.78,0),WHITE,1.1)
    if shim:
        for i in range(4):
            q=math.radians(i*90+45)
            for r in (9.94,11.925):
                u.line(*p(r*math.cos(q-.17),r*math.sin(q-.17)),*p(r*math.cos(q+.17),r*math.sin(q+.17)),O,2.4)
    else:
        u.line(*p(0,-14.5),*p(0,14.5),O,1.75*scale)
        u.line(*p(0,-14.5),*p(0,14.5),PEACH,.8,[3,3])
    return p

frame('01   /   Before assembly','Lock the insert to the barrel','One transverse pin passes through six walls. It is cut from 1.75 mm PETG filament. The CAD and print files show the undrilled blanks. The holes are matched after printing, with the mechanism off the machine.')
u.rect(33,132,W,260,FOG,7)
u.text(49,153,'AXIAL SECTION THROUGH CAP STRIPE',8,SOFT,True)
u.text(484,153,'END SECTION',8,SOFT,True,'center')
x=321
y=277
s=5.81
Z=lambda v:x+(v-68)*s
Y=lambda v:y-v*s
def slab(a,b,lo,hi,col,rad=0):
    u.rect(Z(a),Y(hi),s*(b-a),s*(hi-lo),col,rad)
for sign in [1,-1]:
    def band(a,b,lo,hi,col):
        lo,hi=sorted([lo*sign,hi*sign]);slab(a,b,lo,hi,col,.35)
    band(25,65,10.2,11.8,C)
    band(25,64.4,7.9,9.75,P)
    band(57.9,65.35,12.025,15,B)
    band(65.35,68,3.2,15,B)
    band(49.2,57.2,12.25,16.9,G)
    band(58.75,63.75,15,15.2,GOLD)
u.line(Z(24),y,Z(71),y,SOFT,.6,[3,3])
slab(60.375,62.125,-14.6,14.6,O)
u.line(Z(61.25),Y(-15.3),Z(61.25),Y(17.3),O,.7,[3,2])
u.line(Z(68),Y(15.1),Z(68),Y(17.3),SOFT,.6)
u.line(Z(61.25),Y(16.7),Z(68),Y(16.7),SOFT,.9)
for i in [61.25,68]:u.dot(Z(i),Y(16.7),1.7,O)
u.text(Z(64.625),Y(18.1),'6.75',9,O,True,'center')
u.text(86,258,'Sealed sample ends',8,INK,True)
u.text(86,270,'before the pin path',8,INK,True)
u.text(86,297,'Toward motor',8,SOFT,True)
u.pointer(153,303,85,303,SOFT,1,4)
u.text(226,162,'Stand',7.9,SOFT,True,'center')
u.line(226,166,Z(53.2),Y(16.9),G,.7)
u.text(333,235,'Front',8,SOFT,True)
u.text(333,247,'face',8,SOFT,True)
u.pointer(350,253,Z(68),Y(4),G,.75,3)
u.line(381,159,381,372,LINE,.9)
p=cap(472,254,4.95)
u.text(472,171,'Stripe up',8,O,True,'center')
u.text(472,350,'Split stays horizontal.',8.5,INK,True,'center')
u.text(472,363,'Grip holes stay clear.',8.5,SOFT,False,'center')
label(35,411,B,'Cap');label(109,411,C,'Barrel');label(192,411,P,'Two insert halves')
label(326,411,O,'PETG pin');label(418,411,GOLD,'Insulating band')
u.text(33,430,'Enlarged diagram. Measure from the flat outside face of the cap. Chamfers and fitted shims are omitted.',8,SOFT)
note(33,462,1,'Dry-fit, mark and align the four printed pieces',
'Test the bore on scrap. Shim first using p. 2. Seat both insert halves against the closed end. Align the rear flange notch, upper half and cap stripe. Leave the cap 0.35 mm short of bottoming on the barrel nose. Mark the matched orientation. The barrel should extend 7.10 mm into the cap.',525)
note(33,543,2,'Match-drill only the detached, empty plastic assembly',
'Use a supported cradle and guide, with the pieces clamped. Centre the hole on the diameter through the stripe, 6.75 mm back from the cap face. Keep the centre within ±0.25 mm laterally and ±0.30 mm axially. Cross the split at a right angle. Keep the swarf out of the mechanism.',604)
note(33,623,3,'Check every wall and the pin fit',
'Use a sharp bit and test the resulting bore. Aim for 0.05–0.10 mm over measured pin diameter, about 1.80–1.85 mm for 1.75 mm filament. Remove burrs and swarf. A straight pin must slide through all six aligned holes with light finger pressure. Reject cracks, oval holes and melted edges.',686)
u.caution(33,704,W,'Workshop operation only',
'Use a guided tool and eye protection. Never drill a magnet, a sample, a loaded rotor or the assembled scanner. If the holes cannot be matched or the material splits, keep the motor disconnected.',69)
u.end()

frame('02   /   Fit and access','Set the fit before pinning','Use only dry, nonmagnetic, electrically insulating material. Keep the pin and shims well away from the imaging region. Measure the parts after cooling. Both pieces should centre repeatably with no perceptible rock.')
u.rect(33,135,255,190,FOG,6)
u.rect(300,135,262,190,FOG,6)
u.text(160,154,'EQUAL PADS AT FOUR DIAGONALS',8.4,SOFT,True,'center')
u.text(431,154,'SERVICE POSITION FROM THE CAP',8.4,SOFT,True,'center')
cap(160,232,4.26,shim=True)
u.text(160,311,'Red pads shown oversized',8.1,SOFT,False,'center')
for xx in [338,509]:
    u.rect(xx,170,14,121,G,1)
    u.text(xx+7,304,'G2' if xx<360 else 'G1',8.2,SOFT,True,'center')
p=cap(430,229,4.03,20)
u.pointer(*p(0,18.1),*p(0,14.8),O,1.1,4)
u.line(430,156,430,168,SOFT,.8,[2,2])
u.text(390,172,'20°',9,O,True,'right')
for dx in (-4,4):u.dot(430+dx,305,2.3,GOLD)
u.text(449,308,'RF leads',8,SOFT,True)
note(33,352,1,'Shim to the actual gap',
'Subtract the outside diameter from the bore, then divide by two. Nominal radial gaps are 0.45 mm at the insert and 0.225 mm at the cap. Add equal, short polyimide pads in small increments. Keep the seams, pin holes, small centre holes, grip holes and journals clear. Avoid a tight press fit.',413)
note(33,431,2,'Check both ends of the insert',
'Fit two sets of four narrow pads centred 16 and 98 mm from its closed end, about 6 mm long each. Fit four short pads inside the cap sleeve. Trim every edge. Check the actual minimum specimen channel with both halves together. A loose seam can close under load.',490)
note(33,508,3,'Test with the empty assembly off the machine',
'Fix the barrel without crushing it. With both pad stations inside and the insert 10 mm proud, a gentle tangential pull of 0.20 N at its rim should leave it still. Test the unpinned cap separately with 0.08 N. Equivalent hanging masses on a light cord are about 20 g and 8 g. Check both directions. Remove the cord.',570)
note(33,589,4,'Seat, pin and cover both ends',
'Cut a straight, smooth piece about 29.2 mm long. Centre it below both surfaces. Retain the ends with a single taut 5 mm wide band of thin insulating tape centred on the pin. Press down the overlap. Keep the entire rotating diameter at or below 30.40 mm, with no loose edge. Test the fit again after every insertion.',651)
note(33,669,5,'Service only at rest with USB and DC disconnected',
'Approach the pin line about 20° left of vertical when viewed from the cap. Work clear of the receiver leads. A short nonmetallic pusher helps removal. Do not force a gearbox or move wiring for access. If the pin will not clear, stop and service the mechanism on the bench.',732)
u.caution(33,741,W,'Do all fit checks without magnets or power first',
'Never reach into moving parts. Do not operate with a loose pin, a rubbing cap or an unrestrained sample.',49)
u.end()
frame('03   /   Evidence and sign-off','Check the real rotation','A command count cannot detect a slipping insert. Check through a barrier. Keep the rig isolated from people, animals and ferromagnetic objects. Retest after each change in load, print settings, stock or temperature.')
title(147,'How much play matters')
u.para(33,166,W,'Each row uses the same 160 simulated, balanced, lined builds with a coupled motor, gearbox, drive, barrel, insert and cap. The screen flags any insert stop more than 1.5° from its target after take-up. Grip is an assumed static resisting torque. The cap uses half the insert value.',9.2)
xx=[41,203,278,363,444,508]
u.rect(33,208,W,24,DARK,4)
for x,t in zip(xx,['Case','Play, mm','Grip, mN·m','95th, °','Peak, °','Flagged']):
    u.text(x,224,t,8.35,WHITE,True)
for i,(k,title1,play,mu) in enumerate([('shim_only','Shims alone','—','0.40'),('oversize','Large bore','0.30','0.02'),('loose','Pin with little grip','0.10','0.02'),('fitted','Pin and light shims','0.10','0.40'),('snug','Pin and snug shims','0.10','1.50')]):
    y=232+i*22
    a=d['study'][k];s=a['summary']['worst_insert_stop_deg']
    u.rect(33,y,W,22,MINT if i==4 else FOG if i%2==0 else WHITE,0)
    for x,t in zip(xx,[title1,play,mu,'%.2f'%s[2],'%.2f'%s[3],str(a['stop_over_1p5_deg'])]):
        u.text(x,y+15,t,8.8,GREEN if i==4 else INK,i==4 or x==41)
u.para(33,359,W,'Play is actual hole diameter minus actual pin diameter. The 95th percentile and maximum refer to each trial’s worst stop. The pin keeps the parts together. Shimming limits their relative motion. No axial lock is present in the first case.',8.65)
f=d['study']['contact_range']['screening_load_case']
u.para(33,404,W,'Another 108 simulations varied contact stiffness and damping in loose fits. The largest estimated tangential load was %.2f N. With a separate 1 g axial load assumption, a 1.70 mm pin and a 5 mm lever, estimated bending demand was %.1f MPa. This excludes drops, impacts, wear, tape failure and print defects.'%(f['peak_dynamic_N'],f['bending_MPa']),8.95)
title(467,'Test the actual assembly')
note(33,491,1,'Check retention before installing the motor',
'Mark the insert, cap and rear flange. A gentle 1 N axial pull on the cap of the detached barrel must leave the pin captured and the cap seated. Confirm both ends stay below the surface. Check all around for interference, including the wires. Inspect the tape and the body again after a hold as long as the intended scan.',557)
note(33,575,2,'Repeat the sixteen-stop test under a guard',
'Follow p. 14 of the bench guide after the unpowered checks. Compare each actual stop against 22.5° increments after take-up. Check the rear flange and front stripe independently. Require the same index on three runs with the intended dummy load. Confirm the sample has stayed fixed when opened.',641)
u.caution(33,656,W,'Keep the motor disconnected until the dry fit passes',
'Visible motion between the marks, drift while stopped, a damaged pin, wire contact or a skipped step means stop. A single side projection can use a secured stationary sample with the motor disconnected.',66)
field(33,747,'PIN / BORE Ø',96);field(141,747,'ROTATING Ø MAX',100);field(254,747,'WORST STOP',90)
field(356,747,'3 REPEATS',75);field(444,747,'OPERATOR / DATE',118)
u.end()
u.save()
