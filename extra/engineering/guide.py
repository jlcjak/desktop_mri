"""Print the illustrated guide from the saved model, measurements and simulation results."""
from book import *
import csv,json
ART=OUT/'art'
REPORTS=BASE/'extra/engineering/results'
def read(key):return json.loads((REPORTS/(key+'.json')).read_text())
D=json.loads((BASE/'extra/design/dimensions.json').read_text())
projs=json.loads((ART/'projections.json').read_text())
with open(REPORTS/'slices.csv',newline='')as f:slices={x['part']:x for x in csv.DictReader(f)}
with open(BASE/'extra/sourcing/retail.csv',newline='')as f:retail=list(csv.DictReader(f))
assert len(slices)==18 and sum(int(i['quantity'])for i in slices.values())==41
assert len(retail)==21 and sum(int(x['Packs in guest basket'])for x in retail)==31
assert len(set(i['ref']for i in json.loads((BASE/'extra/design/placements.json').read_text())))==147
assert D['coil']['turns']==16 and D['rings']['cube_per_ring']==16
u=Book(OUT/'build-guide.pdf','Desktop MRI   /   Bench guide')
W=u.w-66
R=u.w-33
X=33
def frame(sec,title,desc=None):
    u.frame(sec,title,desc,'Experimental prototype    /    Inanimate samples only    /    21 Dec 2026')
def banner(y,title,body,h=62,c=GREEN,bg=MINT):
    u.rect(X,y,W,h,bg,7)
    u.text(46,y+18,title,10,c,True)
    y1=u.para(46,y+34,W-26,body,8.85,INK,step=12.4)
    assert y1<=y+h+5, (u.n,title,y1,y+h)
def warn(y,t,b,h=62):banner(y,t,b,h,CLAY,PEACH)
def hd(x,y,s,c=INK):u.text(x,y,s,13,c,True)
def title(y,s,c=INK):hd(33,y,s,c)
def sub(x,y,s,c=GREEN):u.text(x,y,s.upper(),8.2,c,True)
def block(x,y,w,title,body,lim,size=9.15):
    u.text(x,y,title,11,INK,True,mw=w)
    z=u.para(x,y+17,w,body,size,SOFT)
    assert z<=lim+3,(u.n,title,z,lim)
    return z
def step(y,n,label,body,bottom,x=33,width=W,sz=9.25,color=GREEN):
    u.badge(x+10.5,y-3,str(n),color)
    u.text(x+30,y,label,11,INK,True,mw=width-30)
    z=u.para(x+30,y+16,width-30,body,sz,SOFT,step=sz*1.41)
    assert z<=bottom+4,(u.n,label,z,bottom)
    return z
def table(y,cols,rows,head=True,line=22,sz=8.65,x=X,ww=W,emph=None):
    assert len(cols)==len(rows[0]),(cols,rows[0])
    for j,row in enumerate(rows):
        assert len(row)==len(cols)
        u.rect(x,y,ww,line,(DARK if j==0 and head else FOG if j%2==1 else '#FAFBFB'))
        for i,(dx,value)in enumerate(zip(cols,row)):
            width=(cols+[ww])[i+1]-dx-13
            b=(j==0 and head) or (i==0)
            color=WHITE if j==0 and head else GREEN if i==0 else INK
            if emph and j and j in emph:color=CLAY
            s=str(value)
            actual=min(sz,sz*width/max(1,pdfmetrics.stringWidth(s,('bold'if b else'regular'),sz)))
            if actual<sz*.87:print('small cell',u.n,round(actual,2),s)
            u.text(x+dx+7,y+.5*line+.34*actual,s,actual,color,b)
        y+=line
    return y
def code(y,lines,x=X,w=W,sz=9.0):
    u.rect(x,y,w,16+len(lines)*14,DARK,5)
    for i,ln in enumerate(lines):
        size=min(sz,(w-22)/(.60*max(1,len(ln))))
        if size<sz*.91:print('small command',u.n,ln,size)
        u.c.setFillColor(HexColor('#EAFAF5'));u.c.setFont('Courier',size)
        u.c.drawString(x+11,u.h-y-17-i*14,ln)
    return y+16+len(lines)*14
def art(name,x,y,w,h,foot='',accent=True):
    path=ART/(name+'.png')
    b=projs[name]
    if accent:u.rect(x,y,w,h,'#EAF0EA',6)
    u.c.saveState()
    pp=u.c.beginPath();pp.roundRect(x,u.h-y-h,w,h,5)
    u.c.clipPath(pp,stroke=0,fill=0)
    x0,y0,scale=u.image(x,y,w,h,path)
    u.c.restoreState()
    if foot:u.text(x,y+h+13,foot,8,SOFT,False,mw=w)
    def project(p):
        z=[p[2],p[0],p[1]]
        a=[v-c for v,c in zip(z,b['centre'])]
        x1,y1=[sum(a[k]*b['axes'][3*k+j]for k in range(3))*scale*b['width']/b['fit'] for j in (0,1)]
        return x0+.5*scale*b['width']+x1,y0+.5*scale*b['height']-y1
    return project
def mark(project,n,xyz,dx,dy):
    x,y=project(xyz);nx,ny=x+dx,y+dy
    u.line(x,y,nx,ny,WHITE,2.4);u.line(x,y,nx,ny,GREEN,1.1);u.dot(x,y,2.4,WHITE,GREEN,1)
    u.dot(nx,ny,10.2,WHITE);u.badge(nx,ny,n)
def route(x,y,pg,title,caption='',width=248):
    u.text(x,y,str(pg).zfill(2),10,GREEN,True)
    u.text(x+26,y,title,10.2,INK,True,mw=width-26)
    if caption:u.text(x+26,y+14,caption,8.25,SOFT,mw=width-26)
    u.c.linkRect('Page '+str(pg),'p'+str(pg),(x,u.h-y-19,x+width,u.h-y+12),relative=0,thickness=0)
def listtext(y,k,v,x=X,w=W,dx=130,sz=9.1,limit=39):
    u.text(x,y,k,sz,INK,True,mw=dx-7)
    end=u.para(x+dx,y,w-dx,v,sz,SOFT,step=sz*1.38)
    assert end<=y+limit+2,(u.n,k,end,y+limit)
def end():u.end()

# 01
frame('Field notes   /   01','A desktop spin-echo scanner','One small specimen turns inside a stationary magnet. A USB console controls the experiment.')
u.image(33,119,W,298,FIG/'machine.png')
u.text(34,432,'REFERENCE RENDER',8,GREEN,True)
u.text(R,432,'360 × 210 × 178 mm    /    15.8 mm sample channel',8.4,SOFT,False,'right')
warn(449,'Hold the order','These are prototype files. Factory placement, the delivered hardware and a real water echo remain unverified. Do the unpowered fit checks first. Keep the magnets packed until the empty machine passes.',66)
title(547,'The first test can use a stationary sample')
u.para(33,566,W,'Leave the motor unplugged. Restrain a sealed tube of water. Confirm a repeatable spin echo against an empty tube. Then acquire a profile and move the tube a known distance. The profile, depth test and single side view all work without rotating the sample.',9.65,SOFT)
for i,(pg,t,cap)in enumerate([
    (2,'Read before building','Field, RF, moving parts and tools'),
    (3,'Count the parts','Parts layout, print order and fit tests'),
    (6,'Make the frame','Base, former, trays, motor and barrel'),
    (11,'Connect the boards','Pin order, jumpers and sample loading'),
    (14,'Bring up the electronics','USB, baseline, drive, tuning and echo'),
    (17,'Show spatial information','Real measurements and simulated limits'),
    (19,'Read the validation notes','Evidence, references and file locations'),
    (20,'Record the first build','A paper checklist for the bench')]):
    route(33+(i%2)*273,625+(i//2)*43,pg,t,cap)
end()

# 02
frame('Preparation   /   Safety','Keep the hazards separate','This is a supervised bench experiment for water and plant material only. Keep people and animals out of the bore.')
warn(129,'The permanent field stays on when the plugs are out','Do not build or operate near implanted or body-worn medical devices. Isolate the work area from children, bystanders and ferromagnetic objects. A small Halbach array still has a fringe field.',67)
step(225,1,'Prepare the bench before opening any packet','Use a rigid, uncluttered surface, an impact barrier, impact-rated eye protection, suitable gloves and secured nonmagnetic fixtures. Check the fasteners and tools away from the work. Move steel tools and electronics out of reach of the field. Keep spare cubes separated, contained and counted.',293)
step(311,2,'Contain every loose magnet','A cube can jump, spin, shatter or trap skin. Handle only one isolated cube at a time behind the barrier. A printed mask assists alignment. It cannot catch a flying cube. Never cut, drill, grind, heat or use damaged magnets. A swallowed magnet requires immediate medical attention.',381)
step(396,3,'Control the load throughout assembly','Prove the fixture and the complete sequence with the trays empty. Use mechanical restraint for each layer while installing the next one. Prevent hands from entering the closing gap. If you cannot hold the layers independently, leave them packed and seek experienced help.',466)
step(480,4,'Remove both supplies before opening, loading or adjusting','Disconnect external DC and USB. Wait for discharge and verify it before touching the board. The nominal series-resonant circuit can develop about 34 V peak from a 5 V supply. Detuning, probe loading and faults change this. The terminal cover is insulating. There is no cover switch.',552)
step(567,5,'Keep the first tests contained','A qualified electronics builder should check the first powered pulses with suitable isolated or differential instrumentation, current limiting and an enclosure. Verify local RF test and emissions conditions before transmitting. Stop at a slipping insert, scrape, crack, jump, heat, smell or unexpected signal.',642)
banner(659,'Prepare these separately','A caliper, nonmagnetic depth gauges and clamps, drill guide, fine bits, countersink and counterbore tools, milliohm-capable meter or lead-zeroed DMM, adjustable current-limited 5 V source, rated low-capacitance scope probe and safe test enclosure are workshop equipment. They are outside the retail basket.',80)
u.url(33,763,'Neodymium magnet precautions','https://www.supermagnete.de/eng/safety-neodymium')
u.url(242,763,'Static field and implant risks','https://www.fda.gov/radiation-emitting-products/mri-magnetic-resonance-imaging/benefits-and-risks')
end()

# 03
frame('Preparation   /   Inventory','What goes into one machine','Full-size layout in extra/media/parts.png. The two gradient boards come from one design. All on-board parts belong in the assembly order.')
u.image(33,127,W,298,FIG/'parts.png')
u.text(33,439,'LAYOUT',8,GREEN,True)
u.text(82,439,'Cubes shown in place. The three setup aids are included. Leads and fasteners are representative.',8,SOFT)
table(455,[0,101,205],[
 ('Group','Use','Order or prepare'),
 ('Stationary field','64 installed','4 × 16 identical 10 mm NdFeB cubes. Select from 80 of one lot.'),
 ('Controller','1 × 150 × 90 mm','Two-layer RP2040 console with all 152 components assembled.'),
 ('Gradient plates','2 × 62 × 130 mm','Same two-layer PCB twice. One populated four-pin header each.'),
 ('RF winding','1 × 16 turns','0.8 mm enamelled copper, allow 2.2 m. Six 2.54 mm shunts.'),
 ('Drive','1 geared motor','28BYJ-48, 5 V, five leads. Driver already on the console.'),
 ('Wiring','2 × four-way','Double female 2.50 mm XH, 200 mm. Five-pin motor extensions.'),
 ('Stack hardware','4 brass M4 ties','Cut to 205 mm. Use 8 brass nuts and 8 thin washers. See p. 6.'),
 ('Other fasteners','Nylon and brass','M3 × 12 (2), M3 × 20 (4), 6 nylon nuts. Six brass 3 × 16 wood screws.'),
 ('Printed pieces','38 + 3 setup aids','Natural or plain PETG. Start with two 1 kg spools for print margin.'),
 ('Base','1 plywood blank','360 × 210 × 12 mm. Cut locally. No fabricated sheet metal.'),
 ('Power','USB data + DC','USB-A to C data cable and regulated 5 V, 3 A, centre-positive DC.'),
 ('Consumables','Separate stock','PTFE film, polyimide tape, PETG pin, clips, tested epoxy and sealed tube.')
],line=21.4,sz=8.75)
u.para(33,754,W,'The current guest basket has 31 packs in 21 product lines. It includes a Hall meter and eye protection. It excludes plywood, workshop equipment, the fab order and freight. Check dimensions and pack contents before any purchase.',8.8,SOFT)
end()

# 04
frame('Print   /   18 files','Print the two gauges first','Use print-queue.pdf with the grouped 3MF layouts in extra/print, or the individual STL files in mfg/print. Both routes give 41 pieces in about 109 hours at the tested settings.')
it=[
 ('fit_tile','Flat face down. Check all holes.'),
 ('fit_plug','Closed end down. Check peg and barrel fits.'),
 ('loading_mask','Wide face down. Check the moving window.'),
 ('stand','Flat outside face down. Feet point inward when fitted.'),
 ('carrier_end','Pocket openings up. End positions 1 and 4.'),
 ('carrier_centre','Pocket openings up. Inner positions 2 and 3.'),
 ('retainer','Flat. Reject cupping, voids and lifted edges.'),
 ('bridge_sleeve','Upright. Match all four lengths.'),
 ('outer_spacer','Upright. Two groups of four, 14.4 mm.'),
 ('middle_spacer','Upright. One group of four, 11 mm.'),
 ('motor_plate','Wide face on bed. Verify shaft alignment.'),
 ('rotor','Large flange down. Check straightness.'),
 ('drive','Shaft socket down. Pins point up.'),
 ('cap','Closed, indexed face down. Inspect the lip.'),
 ('former','Upright. Keep both winding ribs clean.'),
 ('caddy','Closed end down. Match the half-shells.'),
 ('board_post','Upright. Match heights at 8 mm.'),
 ('rf_guard','As exported. Snug supports from the bed only.')]
grid=[('STL stem','Qty','Fill','Brim','Hours','Inspection')]
for key,info in it:
    a=slices[key]
    grid.append([key,a['quantity'],a['infill_pct']+'%',a['brim_mm'],a['total_hr'],info])
table(126,[0,97,128,165,208,252],grid,sz=8.8,line=22.0)
title(575,'Reference slicer settings')
listtext(597,'PETG, 1.75 mm','0.4 mm nozzle, 0.20 mm layers, 4 perimeters, 5 solid top and bottom layers. Gyroid infill. Brim width is in mm. Times include quantity.',limit=40)
listtext(634,'Dimensions','0.45 mm nominal extrusion, 0.42 mm outside. Slicer trial used 0.12 mm elephant-foot compensation. Use the actual clearance checks to tune yours.')
listtext(672,'Material','About 995 g including setup aids. Check your slicer for purge, support and brim material. Use dry filament with no magnetic filler.')
warn(715,'Do not start all the long parts together','The trays and frames make up about 60 hours. Print one frame and one tray after the gauges, inspect them, then release the rest. Stop if layers separate, walls bow or a retained part can work loose.',66)
end()

# 05
frame('Print   /   Fit','Check the small parts cold','Print a tile and a plug before committing to the large trays. Let the plastic return to room temperature. Measure multiple directions and heights.')
u.rect(33,127,W,180,FOG,7)
# Nominal coupon layout with the journal at left, square above the motor socket.
sc=3.63
def tile(x,y):return 210+x*sc,218-y*sc
u.rect(*tile(-36,19),72*sc,38*sc,'#DEE7E2',4*sc,SOFT)
for x,y,d in ((-19,0,24.5),(26,10,4.65),(26,0,5.2),(26,-10,3.6)):
    u.dot(*tile(x,y),d*.5*sc,WHITE,GREEN)
u.rect(*tile(-2.15,12.5),2.3*sc,25*sc,WHITE,edge=GREEN)
u.rect(*tile(5.75,13.25),10.5*sc,10.5*sc,WHITE,edge=GREEN)
u.dot(*tile(11,-8),2.69*sc,WHITE,GREEN)
for sg in (-1,1):
    for ii in range(7):
        dy=1.69+ii*.16
        offset=math.sqrt(max(0,2.69**2-dy**2))
        u.line(*tile(11-offset,-8+sg*dy),*tile(11+offset,-8+sg*dy),'#DEE7E2',.95)
    u.line(*tile(8.9,-8+1.69*sg),*tile(13.1,-8+1.69*sg),GREEN,.6)
for n,x,y,xx,yy in ((1,-19,0,141,218),(2,-1,12.5,206,149),(3,11,8,250,149),(4,26,10,365,182),(5,26,0,365,218),(6,26,-10,365,254),(7,11,-8,250,284)):
    if n!=1:u.line(*tile(x,y),xx,yy,GREEN,.8)
    u.badge(xx,yy,n)
u.dot(464,218,11.8*sc,'#427064',DARK)
u.dot(464,218,10.2*sc,'#265449',DARK)
u.dot(464,218,2.2*sc,MINT,WHITE)
u.text(464,282,'fit_plug',9,SOFT,True,'center')
table(324,[0,123,246],[
    ['Feature','Nominal size, mm','Unpowered test'],
    ['1    Journal','24.50 / plug 23.60','Turn freely all the way around. Repeat in both frames.'],
    ['2    Plate slot','2.30 / board 1.60','Check on the blank edge. No scraping or forced flex.'],
    ['3    Pocket','10.50 square','Use an inert 10 mm gauge. Also check 10.4 depth in tray.'],
    ['4    Tie','4.65 / brass M4','Pass the threaded rod without using it as a tap.'],
    ['5    Dogs','5.20 / peg 4.40','Check entry on the plug. Test full depth on the barrel.'],
    ['6    Motor bolt','3.60 / nylon M3','Slide through without splitting or threading the plastic.'],
    ['7    Shaft','5.38 / across flats 3.38','Try the actual 5 mm shaft, about 3 mm over both flats.']
],line=23,sz=8.7)
title(543,'Tune the slicer, then test the full parts')
step(572,1,'Separate bore error from outside diameter error','Deburr the first layer. Check for seam bulges and ovality. Use internal hole compensation only where required. Scaling the whole machine changes the magnet positions, board seats and shaft spacing.',623)
step(638,2,'Dry-fit the journals and prepare the sample lock','Fit one 0.08 mm liner only on each 5.8 mm journal land, with a flush seam. Leave the former seats bare. Follow retention.pdf to shim and match-drill the four empty plastic pieces on the bench before installing the barrel.',694)
warn(710,'A nominal gap can disappear','At nominal size the lined journal has 0.74 mm diametral clearance. Straightness and frame mismatch consume part of it. Any tight spot, shaft bow or rubbing under assembled load requires correction before running.',70)
end()

# 06
frame('Dry assembly   /   Empty trays','Prove the stack with no magnets','Do the complete rehearsal on an empty base. Leave both supplies disconnected. The four ties establish the separation of the two end frames.')
art('screws',33,127,269,170,'Empty stack with one barrel and the winding shown.')
art('service',313,127,249,170,'Motor on the left. Cap on the right. Plates hidden.')
title(337,'Plywood and fasteners')
step(362,1,'Use base-template.pdf at actual size','Align both sheets at the overlap and check their 100 mm references. The base is 360 × 210 × 12 mm. Transfer the holes only after checking against a dry assembly. Keep the cap and console at the same end.',414)
step(428,2,'Drill the empty base, away from the magnet area','Six top pilots are Ø2.2 mm, 9.5 mm deep. Test pilot size and screw reach on scrap. Four Ø3.7 mm through holes take Ø10 mm recesses, 5.6 mm deep from below. Remove all debris. Check that the nuts sit below the bottom plane.',484)
title(505,'Each brass rod passes through these layers')
table(518,[0,146,238],[
 ['Motor to cap','Length, mm','Parts on each tie'],
 ['Rear structure','8 + 68.8 + 8','Motor plate, one long sleeve, rear stand.'],
 ['Pack','98.2','Four closed trays and spacers 14.4, 11, 14.4. See p. 9.'],
 ['Front structure','8','Front stand. Total between the washers is 191.0 mm.'],
 ['At both ends','2 × (0.50 + 3.2)','One M4 brass washer then a nut. Check real heights.']
],line=22)
code(640,['python check_ties.py measured-ties.csv'])
u.para(33,686,W,'In extra/console, copy ties.csv and record the actual lengths of all four corners, including the bridge. Measure the stack between the washers. Allow for measurement uncertainty. Balance the end projections.',9.2)
warn(719,'Use the longer stock for the real frame','Cut each 250 mm rod to 205 mm and deburr away from the scanner. This adds 2.5 mm per end to the 200 mm CAD ties. Check for full nuts and at least one clean thread beyond each. Never crush the pack or omit the washers.',66)
end()

# 07
frame('Coil   /   Transmit and receive','Wind one continuous solenoid','This is the only hand winding. The two other coil patterns are copper traces on the repeated gradient PCB. The barrel turns inside the stationary former.')
art('wind',33,128,303,163,'16 turns on the Ø30 mm surface. Turn centres span 24 mm at any fixed angle.')
art('wires',347,128,215,163,'Two tails exit under the front journal.')
step(335,1,'Mark the former and leave spare tail length','Start with about 2.2 m of 0.8 mm enamelled copper. Identify the notched rib at the cap end. Put the notch underneath. Allow roughly 250 mm for the rear lead before the first turn and keep excess at both ends until routing is final.',401)
step(413,2,'Wind from the motor end toward the cap','Start at the underside. Follow 16 complete turns at a 1.6 mm pitch, counterclockwise as seen from the cap looking toward the motor. Finish at the underside after 25.6 mm of advance. Keep the enamel intact. Spot-secure the turns with thin insulating tape.',480)
step(495,3,'Dress the ends and check the joint area','Lead the rear end forward below the winding, insulated and clear of all the turns. Pass both through the front slot below the journal. Allow about 170 mm rear and 142 mm front along the modelled paths. Prepare only enough bare copper to sit inside each terminal.',562)
step(577,4,'Measure before connecting to the board','Check the winding for continuity and isolation to the plates and hardware. Expect roughly 0.06–0.08 ohm DC, close to ordinary meter lead resistance. A continuity beep cannot exclude a shorted turn. Check inductance and resonance as well.',644)
u.rect(33,653,W,53,FOG,6)
for j in range(17):
    x=62+j*1.6*mm
    u.line(x,665,x,687 if j%4==0 else 680,GREEN,.8)
    if j%4==0:u.text(x,698,str(j),7.3,GREEN,True,'center')
u.text(160,673,'16 intervals of 1.60 mm. Use the end ticks as start and finish.',8.8,INK,True)
u.text(160,689,'Verify 25.6 mm between the outer marks. Print at actual size.',8.7,SOFT)
banner(720,'Keep the two leads together','The front end is SEND to J6 pin 1. The rear end is TANK to J6 pin 2. Long loops pick up interference and change the tuning. No bare wire may touch the terminal cover or nearby screws.',62)
end()

# 08
frame('Magnet   /   64 individual checks','Mark the poles before loading','Each cube must be magnetised through a pair of opposite faces. A square pocket accepts multiple wrong orientations. Use pole-template.pdf for the full-size maps.')
art('poles',33,129,212,212,'Tray 1 seen from the cap, with its lid removed.')
hd(264,146,'Find the top notch')
u.para(264,165,291,'The orange side is north and the blue side is south in this illustration. On actual parts use a signed Hall probe. Verify probe direction and range on a known reference.',9.3)
u.para(264,230,291,'Slot 1 is at three o’clock. Count counterclockwise in 22.5° steps. The north arrow turns by 45° with every slot, repeating after eight. North always lies in the tray plane.',9.3)
u.dot(269,314,5,'#D95F24');u.text(283,317,'NORTH',8.4,CLAY,True)
u.dot(396,314,5,'#2E6D8F');u.text(409,317,'SOUTH',8.4,BLUE,True)
step(394,1,'Measure and sort before bonding','Use a fixed nonmagnetic stop for repeatable centre and standoff. Isolate the other cubes far from the probe. Record equal-geometry readings of the two pole faces with N positive and S negative. Label each cube. Reject damaged, inconsistent or out-of-tolerance pieces.',460)
code(472,['python sort_cubes.py measured-cubes.csv --out tray-order.csv'])
u.para(33,518,W,'Copy cubes.csv and fill the first three columns. Remove unused rows. The sorter needs at least 64 tested pieces. It assigns the best-matched set to the slots. Compare every north direction with the printed maps.',9.2)
step(564,2,'Rehearse the sliding mask and lids with inert blocks','The mask’s projecting register faces the opening. The window must clear each pocket when centred and cover its neighbours. Make sure a closed lid can sit flat, with no cube proud and no cured resin on the joint faces, rod holes or inside the bore.',629)
step(642,3,'Use a fixture with independent mechanical restraint','Follow the precautions on p. 2. Only proceed with verified retention and a tested adhesive compatible with the plating and PETG. Keep the cubes under restraint through cure and lid installation. A pressed-in cube or a piece of tape is insufficient.',706)
warn(720,'Stop if restraint or adhesion is uncertain','The printed mask is a positioning aid. The completed stack relies on the continuous lids and tied frames. Simulations do not establish safe handling of loose magnets or the strength of the glue joint.',64)
end()
# 09
frame('Magnet   /   Axial order','All four lids face the cap','Check polarity in a restrained fixture before fitting a tray to the rods. A face-for-face reversal still fits the hole pattern. The correct signed field points right when viewed from the cap.')
art('stack',33,126,262,172,'Layers separated for clarity. All four dark lids face the front.')
u.text(312,150,'FROM MOTOR TO CAP',8.4,GREEN,True)
for i,(tp,a,field) in enumerate([('1   End','48.04','+21.36'),('2   Centre','54.45','+14.67'),('3   Centre','54.45','+14.67'),('4   End','48.04','+21.36')]):
    y=180+23*i
    u.text(312,y,tp,9.3,INK,True);u.text(384,y,'R '+a+' mm',8.9,SOFT)
    u.text(550,y,field+' mT',9.3,GREEN,True,'right')
u.para(312,275,239,'Fields are isolated values at the centre of each tray in its magnet plane. The model assumes 1.24 T remanence. Real lots differ.',8.65)
title(353,'Install each 12.6 mm tray with its 2 mm lid')
x=45
for width,k,shade,col in [(8,'Rear',DARK,WHITE),(14.6,'1',GREEN,WHITE),(14.4,'14.4',HINT,INK),(14.6,'2',GREEN,WHITE),(11,'11',HINT,INK),(14.6,'3',GREEN,WHITE),(14.4,'14.4',HINT,INK),(14.6,'4',GREEN,WHITE),(8,'Front',DARK,WHITE)]:
    dx=width*4.425
    u.rect(x,368,dx-.65,30,shade,2)
    if k.isnumeric() and len(k)==1:u.rect(x+dx-8.85,368,8,30,'#369D80',1)
    u.text(x+dx/2,387,k,8.85,col,True,'center',mw=dx-3)
    x+=dx
u.text(45,415,'Section along any tie. Light sections show spacer lengths in mm. Each gap takes four equal spacers.',8.55,SOFT)
step(446,1,'Hold the rear stand independently in the fixture','The deep former seat and foot point inward. The top pair of rods is 104 mm apart. The bottom pair is 107 mm apart. Keep temporary external restraint on the assembly until all hardware is secure. Repeat the empty assembly before using real trays.',502)
step(519,2,'Load the restrained layers in the order above','Start at the rear stand, with the tray floors toward the motor. Control separation, attraction and twist mechanically. Verify each layer before the next one goes on. Keep all four sets of spacers seated.',569)
step(586,3,'Fit the stationary former, then close the front stand','Seat the rear end of the winding former and feed the insulated tails through the lower front slot. Capture the former in the two 2.2 mm seats, each facing inward. Total axial clearance is only 0.4 mm. Keep the two stands parallel.',646)
banner(652,'Signed field at the final sample centre','The first one, two, three and four trays in position contribute about +5.22, +18.04, +30.87 and +36.09 mT cumulatively. Check only with the assembly restrained. One flipped end tray gives about +25.6 mT and a flipped centre gives about +10.4 mT.',76)
u.para(33,749,W,'Keep probe sign and position fixed for the cumulative check. Use field-check.pdf and check_field.py for the isolated trays and the completed centre field. Never force the probe into the bore. Recheck after fitting the hardware.',8.8)
end()

# 10
frame('Drive   /   One moving axis','Install the barrel from the rear','Keep external restraint in place. The rear flange is wider than the journal. Fit the rotating barrel before the motor bridge blocks access.')
art('dog',33,128,321,146,'Motor plate, two-pin drive, rear flange and barrel.')
art('joint',365,128,197,146,'Double-flat shaft and matching socket.')
step(316,1,'Insert the narrow open end from the motor side','Feed through both journals and the former. The 32 mm flange stays behind the rear plate. With supports restrained under full load, check an uncoupled full turn by hand. Stop for any rubbing. Never loosen a loaded tie to free the barrel.',384)
step(397,2,'Mount the motor to the outer side of the bridge','Use two M3 × 12 nylon bolts and nuts on the motor tabs. The round body sits below the shaft. Check the real shaft length, both flats, boss and tab spacing. The reference shaft projects 10 mm with a 6 mm flat section. Do not hammer on a gearbox.',468)
step(479,3,'Engage the two dogs and the four long sleeves','Fit a 68.8 mm sleeve on each rod between bridge and rear stand. Guide the socket over the flats and put both Ø4.4 pins into the flange holes. Nominal insertion is 5 mm. There must be no bottoming, axial preload from the drive or force required to seat the bridge.',548)
step(561,4,'Capture both ends and secure to the plywood','Fit the eight brass washers and nuts. Bring them up evenly across opposite corners without crushing the parts. Confirm full engagement, flat seating and free motion. Secure the two feet with four brass wood screws. Only then release the assembly fixture.',629)
warn(642,'The motor has no encoder or home switch','Do not back-drive a geared motor by force. Any binding, scraping, rocking bridge, loose cap or angular jump means stop. The step count reports commands. The barrel index must confirm actual motion.',66)
u.para(33,730,W,'Reference dimensions at the nominal pose are 0.6 mm behind the rear stand and 0.7 mm ahead of the front stand at the cap. The coupling has 0.9 mm face clearance. Aim to keep all three gaps visible as the barrel turns. Recheck after tightening and after the first short motion test.',9)
end()

# 11
frame('Wiring   /   Gradient pair','One design, two orientations','Face the cap. G1 is on your right. G2 is on your left, rotated 180° about the barrel axis. Both headers are at the cap end and point outward.')
art('fitplates',33,130,320,164,'Slide the plain ends in first, moving toward the motor.')
art('rfend',365,130,197,164,'Front view. The wire routes cross below the cap.')
step(335,1,'Slide each plate through both frames','Fit the plain end into the long slots from the front. The 130 mm board spans roughly 8 mm beyond each outer face. Centre both PCBs, inspect the connector reliefs and retain the boards against sliding with insulating stops outside the slots. Keep moving parts clear.',395)
step(409,2,'Check both unplugged cables with a continuity meter','Check pin numbers against the board pad numbers and the keyed housing at each end. Cable colour is unreliable. Each cable must connect pin 1 to 1, 2 to 2, 3 to 3 and 4 to 4, with no cross-connections. Replace or correctly re-pin a reversed lead, then test again.',474)
table(485,[0,101,207,353],[
    ['Pin','Plate J1','Right G1 to J3','Left G2 to J4'],
    ['1','T in','T source','T middle'],
    ['2','T out','T middle','T return'],
    ['3','A in','A source','A return'],
    ['4','A out','A middle','A middle']
],line=21,sz=9)
u.para(33,612,W,'With the boards unplugged, expect about 2.95 ohms between 1 and 2, about 1.90 ohms between 3 and 4, and isolation between the two circuits. Actual copper weight and contact resistance change the numbers. Compare the two boards.',9.2)
step(670,3,'Use the short paths below the cap','The cable paths measure about 155 and 165 mm. Check the flexible length between housings. Anchor excess on the base, clear of the winding, cap and specimen path. Dress the motor lead separately, about 504 mm in the model.',725)
warn(732,'Reversing a four-way cable can cancel the gradients','The transverse windings drive in the same sense and the axial windings in opposite senses. That difference is built into the console wiring.',56)
end()

# 12
frame('Wiring   /   Console','Connect with both supplies removed','Top view with USB at right. Mount the console on four 8 mm printed spacers with M3 × 20 nylon screws and nuts recessed below the plywood.')
board=art('circuit',33,126,W,314)
for n,x,y,dx,dy in [('1',221.9,70.5,20,-21),('2',83,122,-17,-23),('3',125,134,-27,-25),('4',145,134,25,-25),('5',180,134,26,-29),('6',98.5,61.85,27,-16),('7',84.2,74.62,-17,-19)]:
    mark(board,n,(x-132,-86.4,y+20),dx,dy)
u.text(33,454,'Labels 1–7 correspond to J1–J7. TP3 is ground, TP4 is logic 3.3 V and TP5 is the protected external 5 V rail.',8.55,SOFT)
table(468,[0,110,230],[
    ['Header','Connect','Important checks'],
    ['J1    USB-C','Computer data port','VBUS powers U1 logic and switched U2 analogue supply.'],
    ['J2    DC','5 V regulated, centre +','Check polarity and 5.5 × 2.1 mm retention on the 2.0 mm pin.'],
    ['J3    Plate 1','Right G1','Four pins, straight through. Pin 1 at left on the console.'],
    ['J4    Plate 2','Left G2','Four pins, straight through. Pin 1 at left on the console.'],
    ['J5    Index','5 V motor','Pin 1 is at right. Pins 1–4 are phases. Pin 5 is common +5 V.'],
    ['J6    Winding','Two copper ends','Pin 1 on right is SEND. Pin 2 on left is TANK. Check clamping.'],
    ['J7    Trim','Short across pairs','One shunt per row. See p. 15. Never bridge two rows.']
],sz=8.85,line=22.3)
u.para(33,673,W,'Check every motor extension. The common should have similar resistance to all four phases. Phase-to-phase resistance should be about twice that. Verify phase order separately. The driver is already fitted, so the retail driver board stays out.',9.1)
warn(721,'Fit the RF terminal guard before energising the machine','Two brass 3 × 16 wood screws enter from the top of the printed block. Keep all exposed conductor inside J6. Do not trap a wire under the cover. The cover protects only this area.',65)
end()
# 13
frame('Loading   /   Sealed specimens','Centre the water, then secure it','Disconnect both supplies and verify discharge. Start with an empty, dry carrier. Keep every liquid in a leak-tested, nonmagnetic, closed container. The leaf in the animation illustrates the available space.')
art('seating',33,128,245,124,'Place the specimen in the lower half. Fit the top half.')
art('load',290,128,272,124,'Closed end first. Seat the insert before fitting the cap.')
title(292,'Use the smaller holes to find the coil centre')
x0=78;sc=3.62
X0=lambda v:x0+(v+56)*sc
u.rect(x0,324,sc*120.4,47,HINT,5,SOFT)
u.line(x0,347.5,X0(64.4),347.5,SOFT,.8,[3,3])
for v,d in [(0,2.4),(60,3.8)]:u.dot(X0(v),347.5,d*sc/2,WHITE,SOFT,.8)
u.rect(x0,324,sc*2,47,SOFT,1)
u.line(X0(0),314,X0(0),379,GREEN,1,[3,2])
u.text(x0,317,'REAR',7.9,SOFT,True);u.text(X0(0),311,'z = 0',8,GREEN,True,'center')
u.text(X0(64.4),317,'CAP',7.9,SOFT,True,'right')
u.text(X0(-28),389,'56 mm from the closed end',8.4,GREEN,True,'center')
u.text(X0(32),389,'Larger grip holes near the cap',8.4,SOFT,False,'center')
step(430,1,'Check the actual sample against the 15.8 mm channel','The channel is the physical limit. The central 14–16 mm is the starting imaging region. Measure the tube including its lip, hinge, closure and any padding. A 1.5 mL label does not guarantee fit. Do not cut a closure or force a sample into the holder.',497)
step(508,2,'Locate the liquid mechanically','Align the midpoint of the wet length with the small holes. Put the tapered tip toward the motor. Use inert, dry, nonconductive restraint on both sides to prevent movement under gravity. Check for leakage, a moving air bubble or imbalance. Repeat with the same empty tube type.',574)
step(587,3,'Close both shells, insert and retain','Seat the closed end against the barrel floor. Use the matched orientation and shims from retention.pdf. Check the pin path is completely empty. Fit the cap, pass the PETG pin through all six aligned holes, then retain it with a thin insulating band. Check independent witness marks on the cap and rear flange.',657)
warn(667,'No rotation until the cap and sample are captive','The CAD and animation show the blanks before match-drilling. The loose cap alone cannot retain the load. Fit and prove the lock before rotation. If the pin, cap or specimen can move, leave the motor disconnected.',72)
u.para(33,759,W,'Remove power for every load change. Use nonmagnetic aids only. Never reach into the operating mechanism.',8.8)
end()

# 14
frame('Commission   /   Electronics','Start with USB and no RF','The examples use a terminal in extra/console. Use a separate Python environment. Replace PORT with the actual USB serial device. Install dependencies once. Tests, preview and plan run offline.')
code(127,['python -m pip install -r requirements.txt','python -m unittest discover','python leaf.py preview tube --out simulated-tube','python leaf.py plan --preset profile'])
step(223,1,'Inspect the board and identify the first power source','Check every polarity and every keyed connector against placement-guide.pdf. Check for shorts to ground and between supplies. Disconnect the adapter and loads. Have an experienced builder inspect the regulated USB input with current limiting. Do not expose a computer to an unchecked board.',290)
step(303,2,'Load the included RP2040 firmware','With DC off, use the USB data cable. Hold SW1 BOOT and tap SW2 RESET. Release BOOT when the USB drive appears. Copy leaf.uf2 onto RPI-RP2. After restart the firmware should enumerate as a serial device. Stop if the rails or temperature are abnormal.',372)
code(380,['python leaf.py ports','python leaf.py --port PORT status','python leaf.py --port PORT noise --pairs 12 --out usb-only'])
u.para(33,457,W,'Expect clock_hz 132000000, adc_hz 22000000, receiver 1 and armed 0. The external_5v flag should be 0 with DC disconnected. The analogue rail is switched with the host connection. Check bias and scope stability while connected.',9)
step(509,3,'Check the complete protected assembly','With power removed, finish wiring, guards and enclosure. Verify J2 polarity and plug retention. Use current-limited 5 V for first energisation. Confirm TP3 ground, TP4 3.3 V and TP5 5 V. Repeat status with external_5v now 1. The flag indicates presence only. Measure voltage separately.',576)
code(587,['python leaf.py --port PORT --covered index 64 --period 4000','python leaf.py --port PORT --covered tour --steps 4075.77'])
u.para(33,649,W,'Run the short index first, with no loose specimen. Check movement, motor current, settling and the barrel mark. The second command takes up play, then makes sixteen stops in one revolution. Use it only after the short test passes. Measure the actual half-steps per turn and sign.',9.15)
warn(710,'The --covered switch records your confirmation','It does not sense the cover. The motor is unpowered between moves. Check for drift with the actual load. Disconnect DC and USB before touching the mechanism. An aborted session may finish its current short move or pulse.',72)
end()

# 15
frame('Commission   /   RF','Match the winding to the field','Use the signed centre field with the motor installed and idle. Protons resonate at about 42,577.48 Hz per mT. A correct polarity and a frequency in range are necessary, but neither proves uniformity.')
u.rect(33,128,180,185,FOG,7)
u.text(48,148,'J7    /    USB AT RIGHT',8.3,GREEN,True)
for i,pf in enumerate([47,100,220,470,1000,1000]):
    y=289-i*24
    c=GREEN if i in (2,3)else SOFT
    u.text(50,y+3,str(i+1),8.6,c,True)
    if i in (2,3):u.rect(73,y-8.5,61,17,MINT,3,GREEN)
    for x,num in ((85,i*2+2),(122,i*2+1)):
        u.dot(x,y,6.6,c);u.text(x,y+2.35,str(num),6.7,WHITE,True,'center')
    u.text(199,y+3,str(pf)+' pF',8.75,c,i in (2,3),'right')
block(233,145,329,'One shunt bridges one horizontal pair','The fixed 1,000 pF is always present. Pins 1 and 2 form the bottom row in this view. The highlighted example closes rows 3 and 4 for another 220 and 470 pF.',214)
block(233,225,329,'Example for a 36.087 mT field','The predicted line is 1.5365 MHz. About 6.18 µH effective inductance and 40 pF stray give a peak near 1.5392 MHz. Use the actual field. Magnet grade changes the target frequency.',307)
code(328,['python trim.py --mt 36.087','python trim.py --mt 36.087 --peak 1539200 --rows 3 4'])
u.para(33,391,W,'These calculators never operate the instrument. The second example uses a measured tank peak with the rows known. Remove both supplies before changing J7. Refit the guard and test enclosure after each change.',9.2)
step(448,1,'Compare noise in identical configurations','With the coil in place, record RF-off noise near F, the estimated proton frequency in Hz. Compare USB alone and the connected DC supply. Keep the same coil tuning, cable positions and sample. Change power only with the assembly off.',512)
code(519,['python leaf.py --port PORT noise --hz F --pairs 12 --out quiet','python leaf.py --port PORT noise --hz F --pairs 12 --out with-dc','python baseline.py quiet with-dc --spectrum band.csv'])
u.para(33,597,W,'Investigate narrow peaks, clipping, oscillation, high bias or a rise over 3 dB. The driver output impedance can also change when unpowered. These are diagnostic flags. A quiet baseline is only the first test.',9.1)
step(655,2,'Verify the RF envelope with rated equipment','Before automatic sweeps, have a qualified operator verify the winding, probe setup, off state and the shortest permitted single burst. Monitor the voltage and recovery. The detector is a relative indicator. It cannot certify safe RF voltage.',716)
warn(723,'Stop at unexpected ring-down, clipping or abnormal current','The measurement chain can saturate even on weak external RF. Do not increase supply voltage, bypass protection or attach a grounded probe clip to either live coil end.',63)
end()

# 16
frame('Commission   /   Water echo','Distinguish a real echo from pickup','F means measured frequency in Hz. P means calibrated excitation width in microseconds. The port and letters in the commands are placeholders. Enter each command separately after its checks.')
title(144,'The signal path')
labels=[('J6','One winding'),('D4 / D7','Input clamps'),('U6–U8','Three stages'),('U9','8-bit ADC'),('U3','USB traces')]
for i,(k,v)in enumerate(labels):
    x=33+108*i
    u.rect(x,156,95,46,MINT,5)
    u.text(x+47,174,k,9.25,GREEN,True,'center')
    u.text(x+47,189,v,8.35,INK,False,'center')
    if i<4:u.pointer(x+97,179,x+106,179,GREEN,1,3)
u.para(33,221,W,'The first pulse tips the spins. A pulse twice as long refocuses them after a delay called tau. Expect the echo at twice tau. J6 is also the transmit terminal. A separate detector sampled by U3 measures the burst envelope.',9.15)
step(282,1,'Bracket the tank peak, with a qualified operator monitoring','After the single-burst check, choose a narrow measured range LO to HI around F within 1,100,000 to 2,000,000 Hz. Use a verified low trial width W. The detector response must have a clear interior peak. Re-evaluate the shunts with trim.py if needed.',345)
code(356,['python leaf.py --port PORT --covered tune --start LO --end HI --step 5000 --pulse W --out lc'])
step(410,2,'Look for a reproducible water response','After confirming recovery and voltage at each trial width, compare frequency sweeps with water and with the matching empty tube. Use nutation to test the first broad maximum in pulse width. Start within the safe measured range. The nominal 41 µs is only a prediction.',475)
code(485,['python leaf.py --port PORT --covered sweep --start LO --end HI --step 2000 --pulse W --pairs 4','python leaf.py --port PORT --covered nutation --hz F --start LOW --end HIGH --step 4 --pairs 4'])
u.para(33,546,W,'LOW and HIGH are validated widths in µs, within 2–90. Allow for the doubled refocusing width. Use a fresh output directory for each run. Keep duty, recovery, local RF conditions and thermal limits under supervision.',8.9)
step(601,3,'Record an empty control, then water under the same conditions','Change specimens only with both supplies removed. Repeat the first line with --out water. Repeat both at --tau 1900 using empty2 and water2. Run the second line once. See echo-test.pdf for interpretation.',654)
code(662,['python leaf.py --port PORT --covered echo --hz F --pulse P --tau 1550 --pairs 12 --tr 1.2 --out empty','python check_echo.py empty water empty2 water2 --out timing.json'])
warn(721,'Reject a response that also appears in the blank','Seek a repeatable difference above five combined standard errors. Check both timings, pulse dependence and position. A broad response can leave the timing test inconclusive. Electrical pickup can imitate an echo.',64)
end()
# 17
frame('Measurements   /   Axial test','Does the signal move with the water?','Do this after confirming a repeatable blank-versus-water echo. Use one fixed barrel orientation and change the position of the same sealed tube within its holder.')
step(146,1,'Start with a transverse profile','Enter the measured F and P from p. 16. The profile uses seven transverse encodings at one angle. The result integrates over the sensitive depth. This verifies the T circuit only after appropriate movement and blank controls.',205)
code(217,['python leaf.py --port PORT --covered scan --preset profile --hz F --pulse P --out prof','python verify_capture.py prof'])
step(285,2,'Use the axial circuit alone for a controlled move','Place the midpoint of the wet length 5 mm toward the motor from the centre mark. Record A. Disconnect power, move the same tube 10 mm toward the cap and record B. Return it to the first mark and record A2. Recheck retention before each run. Keep tuning, angular position, orientation and fill unchanged.',352)
code(373,['python leaf.py plan --preset profile --radial 1 --axial 7 --fovz 48 --tau 1550 --pairs 10'])
u.para(33,419,W,'The plan above is offline. For each of A, B and A2 use the following two lines as one command with a space at the break. Substitute a new folder name each time. Then run the last command once.',9)
code(455,['python leaf.py --port PORT --covered scan --preset profile --hz F --pulse P','    --radial 1 --axial 7 --fovz 48 --tau 1550 --pairs 10 --out A'])
code(508,['python check_depth.py A B A2 --out depth.json'])
test=read('depth-study')
case=test['tube_median']
u.rect(33,551,253,161,FOG,6)
sub(46,567,'Simulated axial response')
for j,v in enumerate(test['axis_mm']):
    x=55+j*35.4
    u.line(x,580,x,670,LINE,.5)
    u.text(x,684,'%g'%round(v,1),7.3,SOFT,False,'center')
for j in range(5):u.line(55,670-j*22.2,267.4,670-j*22.2,LINE,.5)
for p,col in zip(case['profiles'],(GREEN,CLAY)):
    for i,v in enumerate(p):
        x=55+i*35.4;y=670-v*22.2
        if i:u.line(x-35.4,last,x,y,col,1.6)
        u.dot(x,y,2.7,col,WHITE,.6);last=y
u.dot(51,701,3,GREEN);u.text(58,704,'A',8,INK,True)
u.dot(87,701,3,CLAY);u.text(94,704,'B',8,INK,True)
u.text(269,704,'Axial position (mm)',7.8,SOFT,False,'right')
block(303,568,259,'Look for direction and return','The modelled tube moves 10 mm. With one imperfect magnet set, its signal-weighted shift is about 3.6 mm. Coil sensitivity and field variation bias the result. The plot uses simulated signed amplitudes on a common scale.',665)
u.para(303,670,256,'Allow at least 8.4 minutes total, plus reloads. A and A2 should agree. Treat warnings as a reason to investigate.',8.8)
warn(729,'This test checks for depth sensitivity','A repeatable phase change supports axial encoding. It does not establish a calibrated distance, usable slice thickness or reliable 3D images.',57)
end()

# 18
import numpy as np
frame('Measurements   /   Examples','What the first images could look like','These simulated reconstructions include finite pulses, an imperfect magnet set and thermal noise. Each image has its own brightness scale. The hero film shows an idealised reconstruction.')
def tilepic(name,layer,x,y,width,height,desc):
    with np.load(REPORTS/'virtual'/(name+'.npz'),allow_pickle=False)as data:
        assert 'Synthetic' in str(data['origin'])
        a=data['recon_sampled']
        b=np.abs(a[:,0,:] if layer is None else a[layer])
        peak=np.max(abs(a))
        info=json.loads(str(data['info']))
    nz,nx=b.shape
    scale=min((width-18)/nx,(height-15)/(nz*(2 if layer is None else 1)))
    dx=scale;dy=2*scale if layer is None else scale
    u.rect(x,y,width,height,'#0B2023',6)
    for iy,v in enumerate(b[::-1]):
        for ix,amp in enumerate(v):
            c=min(float(amp/peak),1.)
            col='#'+''.join('%02x'%round(q+(r-q)*c) for q,r in zip((10,29,33),(244,249,239)))
            u.rect(x+(width-nx*dx)/2+ix*dx,y+(height-nz*dy)/2+iy*dy,dx+.14,dy+.14,col)
    u.text(x+width/2,y+height+15,desc,8.35,INK,True,'center',width)
for j,(name,section,desc)in enumerate([('tube',None,'Water tube  /  side'),('cross',0,'Leaf  /  projected'),('volume',3,'Leaf  /  central plane')]):
    tilepic(name,section,33+180*j,130,169,155,desc)
u.para(33,326,W,'T changes phase across the bore. Turning the specimen gives more projection angles. A changes phase along the bore. When A stays at zero, depth is integrated. When it varies, the reconstruction can separate depth to the extent allowed by sampling and signal.',9.15)
study=read('echo-study')['cases']
grid=[['Preset','Angles','T × A','Minimum','SNR*','Interpretation']]
for key,desc in [('profile','First water profile, transverse only'),('tube','Single side view of a tapered water tube'),('disk','Water projection through depth'),('cross','Leaf projection through depth'),('side','One side view of a leaf'),('volume','7 × 7 × 7 leaf volume, ten angles'),('control','Same spatial grid for a water cylinder')]:
    m=study[key]['median_pack'];g=m['g']
    grid.append([key,g['angles'],str(g['radial'])+' × '+str(g['axial']),'%.2f min'%m['min_minutes'],'%.1f'%m['central_SNR_median'],desc])
table(385,[0,68,124,187,264,311],grid,line=21.5,sz=8.75)
u.para(33,578,W,'* Median modelled central signal divided by one quadrature’s noise. Time excludes transfers, positioning and checks. Grid spacing does not establish physical resolution. The 6.24-minute quick presets are marginal in this model.',8.8)
code(622,['python leaf.py plan --preset tube','python leaf.py --port PORT --covered scan --preset tube --hz F --pulse P --out tube-run','python verify_capture.py tube-run'])
u.para(33,697,W,'For rotation, add the measured --steps and --direction. Counterclockwise looking from the cap is +1. The default initial take-up advances 256 half-steps before setting zero. The optional --track setting needs at least four pairs and multiple angles. It cannot correct poor field uniformity.',9)
banner(744,'Keep the raw files','Preserve run.json, traces.u8, frames.csv, shots.npz, reconstruction.npz and any reference.csv together.',45)
end()

# 19
frame('Evidence   /   Scope','What the checks establish','All values below are calculations or software checks. The machine has no measured image, printer calibration or endurance record. Full numerical evidence is under extra/engineering.')
title(139,'Mechanical evidence')
listtext(162,'Assembly','147 placed items and 353 solids. The intersection check found only six intended wood screw entries into pilot holes. The operating model also checks cable sweeps and the moving envelope.',limit=40)
listtext(211,'FDM variation','18,770 of 50,000 uncalibrated trials cleared every chosen dimensional test. With the assumed calibrated process, 49,943 passed. Neither fraction predicts an individual printer’s yield.',limit=40)
listtext(260,'Loaded frames','An elastic model used different stiffness across and along the layers. In one soft, uneven support case the two bearing centres differed by 0.23 mm. Creep, drops and bond strength are untested.',limit=40)
listtext(308,'Motion','The example 16-stop trajectory finished at 360.02°. Across 160 low-drag balanced, lined cases the largest stop error was 1.33° or less. Extra drag or misalignment caused much larger simulated errors.',limit=40)
title(366,'Signal and fabrication evidence')
listtext(389,'Two copper layers','The main USB section is estimated near 91 ohms differential with local variation at pads and transitions. This is a geometry estimate. Check actual USB enumeration, receiver noise and stability.',limit=39)
listtext(438,'Board checks','Electrical rules, layout rules, schematic parity and plotted copper were checked on both designs. Library placement checks covered 474 contacts across the two unique designs. The fab’s live placement preview is still required.',limit=39)
listtext(486,'Receive chain','The simplified three-stage model gave about 69.8 dB at 1.537 MHz. A fully recovered 1 mL water signal is only about 0.57 µV peak at the coil. Real noise or instability can obscure it completely.',limit=39)
listtext(536,'Mechanical loading','The static magnetic calculation gives about 13 N across the central gap. This does not bound the impact of loose magnets. Enclosure, retention and handling still require physical validation.',limit=39)
title(591,'Where to inspect the design')
for i,(k,v)in enumerate([
    ('Mechanical reference','mech/motorized_open.step  ·  extra/assembly-viewer.html'),
    ('Board sources','boards/console  ·  boards/gradient'),
    ('Fabrication outputs','mfg/console  ·  mfg/gradient  ·  mfg/print'),
    ('Controller and host','extra/firmware  ·  extra/console  ·  extra/scan-lab.html'),
    ('Templates','base-template.pdf  ·  pole-template.pdf  ·  placement-guide.pdf')]):
    listtext(615+i*22,k,v,dx=130,sz=8.85)
u.line(33,725,R,725)
u.url(33,746,'RP2040 reference','https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf')
u.url(176,746,'ADC08100 data sheet','https://www.ti.com/lit/ds/symlink/adc08100.pdf')
u.url(325,746,'OPA356 reference','https://www.ti.com/product/OPA356')
u.url(455,746,'UCC27614','https://www.ti.com/product/UCC27614')
u.text(33,775,'Safety references are on p. 2. Assembly orientation checks are in placement-guide.pdf.',8.7,SOFT)
end()

# 20
frame('Record   /   One sheet per build','Bench record','Use one sheet for each build or major change. Mark a line only after a physical check. Record the evidence folder. Leave unresolved items blank and pause at the first failed check.')
for x,w,t in ((33,218,'Date and operator'),(269,293,'Build identifier and evidence folder')):
    sub(x,144,t)
    u.line(x,170,x+w,170,SOFT,.7)
def row(y,label,entry=''):
    u.rect(33,y-8.5,10,10,None,1.6,SOFT)
    u.text(52,y,label,9.25,INK,mw=331 if entry else 504)
    if entry:
        u.text(393,y,entry,8.2,SOFT);u.line(451,y+2,R,y+2,SOFT,.65)
def section(y,label):
    u.rect(33,y,W,24,MINT,4);sub(43,y+16,label)
section(187,'01    Procurement and mechanical fit')
for i,(k,v) in enumerate([
    ('Factory overlay, pin 1, all headers, stock and order quantities','Quote ID'),
    ('Print gauges, actual openings and four measured tie margins','Min tip, mm'),
    ('Empty rehearsal, flat seat faces, free barrel and captive insert','Gap, mm'),
    ('All poles checked individually, lids face cap, restraint verified','Lot'),
    ('Final signed field at centre with hardware installed','mT / °C')
]):row(232+25*i,k,v)
section(352,'02    Connections and first power')
for i,(k,v)in enumerate([
    ('Two straight four-wire leads, T and A resistance, motor common','T / A, ohm'),
    ('Ground and supply checks, no shorts, regulated centre-positive DC','5 V / 3.3 V'),
    ('Guard, external enclosure, current limit, status, no mechanical slip','Steps / turn'),
    ('No clipping, adequate recovery and quiet USB / DC comparison','Change, dB'),
    ('Verified shunts, tuned frequency, pulse width and peak voltage','Rows / Vpk')
]):row(396+25*i,k,v)
section(516,'03    Signal evidence')
for i,(k,v)in enumerate([
    ('Fresh empty and water runs with unchanged settings','Hz / µs'),
    ('Repeatable difference, follows pulse timing and nutation','Diff. / SEM'),
    ('A, B and return to A, same water sample, signed response','Shift, mm'),
    ('Verified raw data, reference stability, repeats and sample motion','File ID')
]):row(560+25*i,k,v)
sub(33,675,'Discrepancies and next action')
for y in [700,723,746]:u.line(33,y,R,y)
u.text(33,775,'This record documents prototype testing. It does not confer safety, medical or regulatory approval.',8.3,CLAY,True)
end()
assert u.n==20
u.save()
