"""Show what changes when the echo delay is varied, without moving the tube during either recording."""
import json
from book import *
d=json.loads((BASE/'extra/engineering/results/echo-timing.json').read_text())
u=Book(OUT/'echo-test.pdf','Desktop MRI   /   Bench guide, p. 16')
W=u.w-66
R=u.w-33
u.frame('01  /  Stationary water test','Does the signal follow the pulse timing?',
        'Keep the motor unplugged and the tube secured. Use only after the electrical and RF checks on pp. 14–16. Compare an empty tube with a matching water tube, first at a short delay and then a longer one.',
        'Illustrative simulation    /    No measured echo or image    /    Inanimate samples only')
u.rect(33,130,W,237,FOG,7)
u.text(49,150,'SIMULATED WATER TUBE',8,GREEN,True)
for x,col,label in [(251,GREEN,'Example magnet set'),(409,BLUE,'Uniform field limit')]:
    u.line(x,147,x+14,147,col,1.8)
    u.text(x+19,150,label,8,INK,True)
X=lambda v: 91+(v-1000)*438/1500
for j,tau in enumerate(d['taus_us']):
    y=231+87*j
    u.text(47,y-52,'TE',7,SOFT,True)
    u.text(47,y-38,f'{2*tau/1000:.2f} ms',8.4,INK,True)
    yv=lambda v:y-5.7*v
    u.rect(X(tau-80),y-66,X(tau+80)-X(tau-80),66,MINT)
    for v in (0,5,10):
        u.line(91,yv(v),X(2500),yv(v),LINE,.6)
        u.text(85,yv(v)+2,str(v),7.4,SOFT,False,'right')
    u.line(X(tau),y-66,X(tau),y,GREEN,.68,[2,2])
    s=d['taus_us'][1-j]
    u.line(X(s),y-66,X(s),y,CLAY,.8,[3,3])
    for case,col in (('tube_nominal',BLUE),('tube_median',GREEN)):
        sig=d['models'][case]['trace'][j]['trace_mV']
        p=[(X(tau+t),yv(v))for t,v in zip(d['offsets_us'],sig)]
        for a,b in zip(p,p[1:]):u.line(*a,*b,col,1.6)
for ms in (1,1.25,1.50,1.75,2,2.25,2.5):
    u.text(X(ms*1000),333,f'{ms:.2f}',8,SOFT,False,'center')
u.text(49,353,'mV at ADC',8,SOFT,True)
u.text(307,353,'Time from the refocusing pulse (ms)',8,SOFT,True,'center')
u.text(33,390,'Move the echo without turning anything',12,INK,True)
u.para(33,407,W,'The second pulse comes after a delay called tau. The echo appears about one more tau later. Increase tau by 350 µs and the echo should move 350 µs to the right of that second pulse. A fixed delay after the second pulse stays at one position. Green shows the predicted window. The dashed line marks the competing time.',9.1)
u.text(33,459,'Four separate records, one offline comparison',12,INK,True)
for i,(directory,sample,delay) in enumerate([('empty','Empty',1550),('water','Water',1550),('empty2','Empty',1900),('water2','Water',1900)]):
    x=33+i*(W+5)/4
    u.rect(x,471,(W-15)/4,45,HINT,4)
    u.text(x+9,488,f'{i+1}     {directory}',9.7,GREEN,True)
    u.text(x+9,504,f'{sample}    /    {delay} µs',8.5,INK)
u.para(33,535,W,'Use the echo command on p. 16 for each folder. Remove USB and DC and verify discharge before changing a tube. Keep tuning, pulse width, timing offset, position and cable routing identical. Each record uses 12 pairs at 1.2 s. After all four, run this once in extra/console.',9)
u.rect(33,575,W,25,DARK,4)
u.text(45,592,'python check_echo.py empty water empty2 water2 --out timing.json',9,WHITE,True)
u.para(33,621,W,'The program reads back the raw samples, excludes the first pair and compares the two phases. At each delay it checks a 160 µs window at both times. Read timing.png and the numeric results in timing.json. A warning means stop and investigate. Keep the four folders.',9)
u.text(33,674,'How to read a clean result',12,INK,True)
u.para(33,690,W,'Both water differences must clear five combined standard errors. Each should exceed the alternate timing by two estimated errors. The two halves must agree in phase, and the empty response must be small. These are practical screens. Repeat independently and test pulse width and position.',9)
u.caution(33,730,W,'A very uniform field can give a flat response','The blue curve is nearly level. Timing alone cannot distinguish this case from constant pickup. Check the blank and measured field, and investigate with independent controls before claiming resonance.',57)
u.end()
u.save()
