"""Print a separate field and clearance worksheet to accompany the guide."""
from book import *
import json
folder=BASE/'extra/engineering/results'
read=lambda n:json.loads((folder/(n+'.json')).read_text())
study=read('grade')
nom=study['reference']
cases=study['graded']
trials=read('field-trials')
fits=read('loaded-fit')['cases']
rx=read('grade-reception')['cases']
assert sum(t['holds'] for t in trials['assemblies'][1:])==18000
assert fits[-1]['journal']['fail']==8338 and fits[-2]['journal']['fail']==43
assert max(j['loss_dB']for j in rx)<1.36
d=Book(OUT/'field-check.pdf','Desktop MRI   /   Bench sheet')
R=d.w-33;w=R-33
d.frame('Magnet  /  Guide pp. 8–10','Check the field before connecting power','Use only with a restrained fixture and a qualified builder. Read the precautions on page 2 of the bench guide. Leave the magnets packed if the complete assembly cannot be restrained independently.')
d.image(28,127,254,131,OUT/'art'/'stack.png')
d.text(287,148,'Keep the same probe direction',11,INK,True)
d.para(287,166,272,'Face the cap end. Positive X points to your right. Each tray lid faces you. Mark the lid side and the top edge of each closed tray. Check a known pole before and after each series.',9)
d.para(287,224,272,'Use the same signed meter, range and orientation. Keep other magnetic objects out of the measurement.',9)
d.text(33,288,'Measure each tray at its own centre, then the whole stack at the sample centre',11.4,INK,True,mw=w)
d.rect(33,303,w,23,INK,4)
for x,t in ((43,'Reading'),(195,'1.24 T model'),(295,'W-10-N range*'),(410,'Your signed mT'),(518,'Lid')):
    d.text(x,318,t,8.35,WHITE,True)
def seq(s):return [*s['isolated_mT'],s['field_mT']]
for i,(a,b,c,title) in enumerate(zip(seq(nom),seq(cases[0]),seq(cases[-1]),['1    Motor end','2    Inner','3    Inner','4    Cap end','All four in place'])):
    y=326+i*24
    d.rect(33,y,w,24,MINT if i==4 else FOG if i%2==0 else WHITE)
    d.text(43,y+16,title,9,INK,True)
    d.text(217,y+16,'+%.2f'%a,9,INK,False,'center')
    d.text(328,y+16,'+%.2f to +%.2f'%(b,c),8.7,INK,False,'center')
    d.line(410,y+18,487,y+18,SOFT,.55)
    if i<4:d.rect(520,y+6.5,11,11,WHITE,1.3,SOFT,.7)
    else:d.text(525,y+15,'All',8.4,GREEN,True,'center')
d.para(33,463,w,'* Finite-cube estimates for matched magnets at 9.9–10.1 mm and 1.29–1.32 T in the nominal pockets. Real lots, sensor offset and the fitted motor change readings. The ungraded retail pack has no specified range.',8.65)
d.text(33,505,'Check five readings offline',11,INK,True)
d.para(33,522,w,'From extra/console, replace all five numbers with your readings in mT. The example uses simulated values.',8.9)
d.rect(33,534,w,28,INK,4)
d.text(45,552,'python check_field.py 21.36 14.67 14.67 21.36 36.09',10.3,WHITE,True)
d.para(33,580,w,'Keep the assembly restrained if any sign is wrong, if the relative tray strengths disagree by more than 5% or if the centre is over 6% from the prediction. Recheck direction, position and zero first. These are screening thresholds. One reversed cube can escape this check. Use the pole sheet for all 64 cubes.',8.9)
d.caution(33,629,w,'Verify free motion with the full load supported and the drive uncoupled','With both supplies removed and the supports fully restrained, check the empty barrel through a complete turn before engaging the motor. Stop for rubbing or tight spots. Never use the motor to force a fit. Do not loosen a loaded tie to free the barrel. Recheck the running gaps after fastening the feet.',81)
d.para(33,730,w,'At the strongest corner the centre interface carried 15.46 N in place. Loose magnets can exert greater forces. Under extra one-sided loading, 8,338 of 50,000 calibrated cases fell below the 0.06 mm radial clearance target. Check the real assembly. A centre reading cannot establish homogeneity or an echo.',8.55)
d.url(33,784,'W-10-N data and precautions',study['source'])
d.text(R,784,'Reference +X field     /     42.5775 kHz per mT',8.45,SOFT,False,'right')
d.end()
d.save()
