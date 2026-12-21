"""Print a dated purchasing snapshot. No sessions, account data or cart actions."""
from book import *
import csv, json
from decimal import Decimal
from collections import Counter
from urllib.parse import urlparse
S=BASE/'extra/sourcing'
def read(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.reader(f))[1:]
cart=read(S/'retail.csv')
options=read(S/'alternatives.csv')
parts=read(BASE/'mfg/parts-stock.csv')
assert len(parts)==54 and sum(int(p[6])for p in parts)==154
assert all(p[5]=='economic' and int(p[8])>=int(p[7])for p in parts)
assert len(cart)==21 and sum(int(c[3])for c in cart)==31
assert all(r[7].endswith(r[0]) and Decimal(r[5])==int(r[3])*Decimal(r[4])for r in cart)
total=sum(Decimal(r[5])for r in cart)
quote=sum(int(r[6])*Decimal(r[9])for r in parts)
date=min(r[10]for r in parts)[:16].replace('T',' ')
d=Book(OUT/'order-notes.pdf','Desktop MRI   /   Sourcing')
wide=d.w-66
def frame(sec,title,desc):
    d.frame(sec,title,desc,'21 December 2026   /   Greece   /   No orders placed')
def item(x,y,w,title,body,h=62,fill=FOG):
    d.rect(x,y,w,h,fill,6)
    d.text(x+12,y+18,title,10,GREEN,True)
    y1=d.para(x+12,y+34,w-24,body,8.85,INK,step=12)
    assert y1<=y+h+6,(title,y1,y+h)
def heading(y,s):d.text(33,y,s,13,INK,True)
frame('01   /   Retail','Hold the order','The requested arrival date is Sunday, 3 January 2027. None of the 21 product lines has a confirmed arrival by then. These are the contents of the Amazon.de guest session, with click-through product links.')
d.caution(33,127,wide,'31 packs   /   €%.2f before shipping'%total,'The session was signed out. The basket may be absent from another browser or account. Product-page delivery estimates are for Greece. Any offer or tax shown at checkout can change.',62)
shortdates=['31 Dec – 7 Jan','7 Jan','7 Jan','7 Jan','12 Jan*','5–21 Jan','7 Jan','7 Jan','6–22 Jan','7 Jan','12 Jan','7 Jan','12 Jan*','7 Jan','7 Jan','7 Jan','7 Jan*','7 Jan','7 Jan','7 Jan','7 Jan']
names=['10 mm cubes, 10 per pack, grade unknown','Signed Hall meter','Impact goggles, check rating','M4 × 250 mm brass rod + two nuts','Brass washers, 4 × 9 × 0.5 mm','Brass wood screws, 3 × 16 mm','Nylon M3 screw and nut set','5 V 28BYJ-48, two motors','0.08 mm PTFE film, 10 mm wide','0.8 mm enamelled copper wire','2.54 mm shunts','200 mm multipack, need two XH 4-way F/F','4S five-pin, 150 mm XH extensions','Adhesive cable clips','Polyimide tape','5 V DC 3 A adapter, EU','USB-A to C data cable','1 kg white PETG','1 kg dark green PETG','Two-part adhesive, test on actual PETG','Capped 1.5 mL tubes']
expected="B0HNSX6Z33 B0FD33DN97 B081T7L8Y1 B0FSXDYYXD B0G1SQN5ZN B0FX2PCBMX B0H3HCQ98X B0CW9ST4XM B0C58WG9ZV B0GHZVH1PD B0G8DTQBPP B0BFHNZVQX B096DNZ8N8 B0FKYR9FJQ B087RLC85B B0BYS9Y2B6 B0GXNPDCFC B07FXGXFH3 B0GT4G9LYK B001BS2INM B0D6RKQ9K2".split()
assert expected==[r[0]for r in cart]
d.rect(33,204,wide,23,DARK,3)
for x,t in ((41,'Item'),(245,'Link'),(338,'Packs'),(380,'Line total'),(455,'Best displayed')):
    d.text(x,219,t,8.75,WHITE,True)
for i,r in enumerate(cart):
    y=227+i*22
    d.rect(33,y,wide,22,FOG if i%2==0 else WHITE)
    d.text(41,y+14,names[i],8.35,INK,mw=198)
    d.url(245,y+14,r[0],r[7],8.1)
    d.text(355,y+14,r[3],8.5,INK,True,'center')
    d.text(426,y+14,'€'+r[5],8.5,INK,False,'right')
    d.text(455,y+14,shortdates[i],8.35,CLAY if i in (0,3,8) else INK,i in (0,3,8))
d.para(33,708,wide,'* Faster delivery option shown. See extra/sourcing/retail.csv for both estimates and included quantities. The cart does not cover the boards, plywood or bench equipment. Grobotronics could not be used. The .gr certificate did not match and the .com shop required a browser challenge.',8.65)
d.url(33,769,'Open the basket in the same profile','https://www.amazon.de/gp/cart/view.html')
d.end()
frame('02   /   Boards','Two designs, three installed PCBs','No fab basket, stock reservation, binding price or delivery commitment exists. The sign-in challenge blocked final PCBA mapping and the placement preview. These notes are for a human review before release.')
d.image(33,121,wide,222,FIG/'boards.png')
item(33,356,256,'1 console   /   150 × 90 mm','Populate all 152 top-side parts, including the USB socket, barrel jack, keyed headers, RF terminal and trim header. Leave test pads and mounting holes bare.',82)
item(300,356,262,'2 plates   /   62 × 130 mm each','Use two copies of the same Gerbers. Populate each J1 header. The T and A coils are copper on the PCB. L1 and L2 on those schematics need no separate component.',82)
heading(464,'Settings to preserve')
d.para(33,482,wide,'Rigid FR-4, two layers, 1.6 mm, 1 oz outer copper, green mask, white legend, lead-free HASL. Select top-side assembly and include through-hole fitting. Five bare boards per design are specified in the fab files. Two assembled copies of each would leave one spare console. Confirm the actual minimums and tooling before committing.',9.2)
heading(551,'Inspection package')
d.para(33,571,wide,'In each mfg subfolder match the name-Gerbers.zip, name-BOM.csv and name-CPL.csv from the same revision. For example, use the three console files in mfg/console. Check the actual parts and their pin 1 orientation on the fab preview with placement-guide.pdf. Ignore earlier drafts and raw anchor exports. Do not accept missing connectors, automatic substitutions or partial assembly.',9.2)
item(33,644,wide,'Stock check   /   '+date+' UTC','All 54 codes had enough stock for five of each PCB at the time checked. %d codes are extended parts. About US$%.2f for the components in one machine excludes boards, spares, labour, loading, process fees, tax and delivery. It is an estimate only.'%(sum(p[4]=='extended'for p in parts),quote),68,MINT)
d.para(33,731,wide,'U4 W25Q16JVSSIQ is marked obsolete. The fab showed %s pieces. Keep the exact part on hold until confirmed for this lot. The firmware and BOM assume this chip. No replacement has been made.'%next(p[8] for p in parts if p[0]=='C131025'),8.9,CLAY)
d.url(33,772,'U4 lifecycle listing','https://www.digikey.com/en/products/detail/winbond-electronics/W25Q16JVSSIQ/6193769')
d.url(257,772,'Winbond termination notice, pp. 2–3','https://www.anglia.com/registration/pcn_ptn/docs/ptn/PTNW25Q16J280126.pdf#page=2')
d.end()
assert len(options)==36
extra_fit=json.loads((BASE/'extra/engineering/results/substitutions.json').read_text())
assert extra_fit['washer_trials'][-1]['raw']['under_pitch_with_measurement_guard']==0
for group in range(4):
    if not group:
        frame('03   /   Local options','Alternative sources for the frame','These are leads for faster supply. Nothing in this list has been added or reserved. Use one source per item, avoid duplicate orders and confirm delivery against the actual postcode.')
    elif group==1:
        frame('04   /   Local options','Motion, wiring and measurement','Sourcing leads only. A matching title does not guarantee fit. Keep the motor, coil and instrument connector requirements unchanged. The links open the supplier or manufacturer information.')
    elif group==2:
        frame('05   /   Express options','Parts with an express route to Greece','These links are candidates from one distributor. Availability comes from public catalogue pages. The live basket and postcode were unavailable. Nothing was added at this shop.')
    else:
        frame('06   /   Fitting alternatives','Which changes need a fit check','The first row records the chosen guest stock. The others are alternatives or shop references. Avoid duplicates. The engineering comparison in extra/engineering/results/substitutions.json uses assumed tolerances.')
    for j,r in enumerate(options[group*9:(group+1)*9]):
        y=124+61*j
        d.rect(33,y,wide,59,FOG if j%2==0 else WHITE)
        d.text(43,y+18,r[0].upper(),7.75,SOFT,True,mw=134)
        d.url(43,y+35,r[1],r[2],8.65,137)
        d.text(43,y+49,urlparse(r[2]).hostname.removeprefix('www.'),7,SOFT,mw=137)
        h=d.para(192,y+17,357,r[3],8.8,INK,step=11.8)
        assert h<=y+65,(r[0],h-y)
    if not group:
        d.caution(33,690,wide,'A better-defined magnet lot changes the design inputs','For W-10-N, the 1.29–1.32 T range at 10 mm predicts 1.60–1.64 MHz. Including edge tolerance gives 1.55–1.69 MHz and up to 15.46 N at the centre interface in place. Handling forces may be higher. Use field-check.pdf and verify retention, tuning and polarity. Keep to one lot.',83)
    elif group==1:
        d.caution(33,690,wide,'Delivery remains unconfirmed','The 0.08 mm adhesive film and complete 4-way leads remain difficult to expedite. Avoid plumbing tape, a different connector pitch or a reversed cable. A later delivery or different seller does not resolve the missing fab sign-off. Leave the order on hold.',78)
    elif group==2:
        d.caution(33,690,wide,'Keep the long threaded stock separate','A 1 m item can change the parcel size and delivery service. These express terms do not cover the boards or the magnet supplier. Do not rely on the whole machine arriving by 3 January.',77)
    else:
        d.caution(33,690,wide,'Cut and finish the four ties before bringing them near the scanner','With a 191 mm frame and 3.2 mm nuts, 0.8 mm washers leave only 0.5 mm per end on the 200 mm rods. The proposed 205 mm ties leave 3.0 mm, or 3.3 mm with 0.5 mm washers. Deburr cut stock and verify every corner with check_ties.py.',81)
    d.end()
d.save()
