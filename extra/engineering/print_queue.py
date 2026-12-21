"""One-sheet print queue with grouped layouts and completion boxes."""
import json
from book import *
d=json.loads((BASE/'extra/engineering/results/print-beds.json').read_text())
u=Book(OUT/'print-queue.pdf','Desktop MRI   /   Bench guide, p. 4')
W=u.w-66
R=u.w-33
u.frame('01  /  Print and inspect','One scanner in 20 print runs',
        'Use the 14 layouts in extra/print or the individual files in mfg/print. Both routes give the same 38 installed pieces and three setup aids. Check a box for each successful run of an entire bed.',
        'PETG    /    Reference bed 220 mm square    /    Validate with your own printer and filament')
u.rect(33,127,W,53,MINT,6)
for x,val,l in [(47,'%.0f h'%d['hours'],'Single nozzle'),(184,'%.0f g'%d['grams']['natural'],'Natural PETG'),(311,'%.0f g'%d['grams']['green'],'Green PETG'),(444,'129 mm','Tallest part')]:
    u.text(x,151,val,15,GREEN,True)
    u.text(x,167,l,8.5,SOFT)
assert d['runs']==20 and d['total_parts']==41
u.rect(33,197,W,22,INK,4)
for x,s in [(43,'3MF file'),(198,'Pieces'),(251,'Fill'),(293,'Brim'),(340,'Mass'),(396,'Time'),(478,'Prints done')]:
    u.text(x,212,s,8.4,WHITE,True)
for i,bed in enumerate(d['beds']):
    r=bed['row']
    y=219+i*23
    u.rect(33,y,W,23,FOG if i%2==0 else WHITE)
    u.dot(46,y+11.5,4.35,WHITE if i<7 else GREEN,SOFT)
    u.text(57,y+15,r['file'],8.55,INK,i in (0,12),mw=137)
    for x,s in [(210,r['parts_per_run']),(262,str(r['fill_pct'])+'%'),(300,r['brim_mm']),(354,'%.1f g'%r['g_per_run']),(414,'%dh %02dm'%divmod(round(r['minutes_per_run']),60))]:
        u.text(x,y+15,str(s),8.6,INK,False,'center')
    for j in range(r['runs']):u.rect(479+18*j,y+6.5,10,10,WHITE,1.4,SOFT,.7)
u.text(33,559,'Each row lists the material, time and number of pieces for one run. Brim width is in mm. Colours are optional.',8.1,SOFT)
u.text(33,586,'Start with 01 on your own printer profile',12,INK,True)
u.para(33,603,W,'The 3MF files contain only the arranged parts. Import at 100% in mm. Keep each group together on the plate and slice layer by layer. Use 0.20 mm layers, 0.4 mm nozzle, four walls, five solid layers top and bottom and gyroid infill. Allow extra filament and time for testing. Repeat the gauges when switching spools.',8.95)
u.text(33,657,'Separate the three lengths on bed 09',12,INK,True)
u.para(33,674,W,'Keep the eight 14.4 mm spacers, four 11 mm spacers and four 8 mm posts in separate labelled bags. On bed 10 the taller barrel sits between the four long sleeves. Check adhesion before leaving tall parts to finish. Inspect a frame and an end tray before repeating the large jobs.',8.95)
u.caution(33,719,W,'Only the RF guard on bed 13 uses supports','Set snug supports from the build plate only. The preview used 25° threshold, 0.35 mm XY gap, 0.20 mm contact gap and three interface layers. Preview the actual toolpaths. Leave the magnets packed during the entire fit check.',65)
u.end();u.save()
