#!/usr/bin/env python3
"""Offline J7 tuning worksheet. This utility has no hardware access.

A probe reads signed Bx in mT at the assembled bore centre from the cap.
Alternatively use a proton line measured on the assembled machine. A measured
tank peak plus the exact row numbers in use estimates L with the present lead
lengths. The peak-detector maximum approximates LC resonance. A peak in a blank
is expected for this test and is not evidence of protons.
"""
import argparse, csv, math
from pathlib import Path
C0, ROWS, GAMMA = 1000., (47,100,220,470,1000,1000), 42577.478
def caps(rows):
    if not all(type(r) is int and 1<=r<=6 for r in rows) or len(set(rows))!=len(rows):
        raise ValueError('List each row once, numbered 1 to 6 starting at pins 1 and 2')
    return C0+sum(ROWS[i-1] for i in rows)
def sweep(file):
    with open(file,encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    x=[int(r['setting'])for r in rows]
    y=[float(r['peak_counts'])for r in rows]
    if len(x)<7 or min(x)<1100000 or max(x)>2000000 or any(b<=a for a,b in zip(x,x[1:])):
        raise ValueError('Use at least seven ordered frequency points on a tune sweep')
    if not all(math.isfinite(v) and 0<=v<3850 for v in y) or max(y)<16:
        raise ValueError('Check the detector, overload and power')
    k=y.index(max(y))
    if k<2 or k>=len(x)-2 or max(y[0],y[-1])>.92*y[k]:
        raise ValueError('The sweep does not clearly bracket the tuning peak')
    if any(v>=.98*y[k] and abs(x[j]-x[k])>40000 for j,v in enumerate(y)):
        raise ValueError('Multiple or broad maxima. Check the winding and measure again')
    return x[k]
def infer(peak,rows,cp=40.):
    if not 1100000<=peak<=2000000 or not 0<=cp<=300:raise ValueError('Check measured peak and stray capacitance')
    return 1e18/((2*math.pi*peak)**2*(caps(rows)+cp))
def choose(target,ind=6.18056,cp=40.):
    if not 1100000<=target<=2000000:raise ValueError('Outside the firmware tuning range. Check units, probe direction and all tray polarities.')
    if not (4.0<=ind<=9.0 and 0<=cp<=300):
        raise ValueError('Unexpected effective inductance or stray capacitance. Check turn count, wire, jumpers and peak.')
    variants={}
    for mask in range(64):
        rows=tuple(i+1 for i in range(6)if mask>>i&1)
        C=caps(rows)
        f=1e9/(2*math.pi*math.sqrt(ind*(C+cp)))
        if 1100000<=f<=2000000:variants.setdefault(C,(abs(f-target),C,rows,f))
    opt=sorted(variants.values())
    if not opt or opt[0][0]/target>.025:
        raise ValueError('No close in-band setting. Investigate the field and tuning before pulsing.')
    return opt
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    target=parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--mt',type=float,help='measured +X field, mT')
    target.add_argument('--hz',type=float,help='confirmed proton frequency, Hz')
    q=parser.add_mutually_exclusive_group()
    q.add_argument('--peak',type=float,help='measured LC peak in Hz')
    q.add_argument('--sweep',type=Path,help='sweep.csv from the tune command only')
    q.add_argument('--uh',type=float,help='effective winding inductance in microhenry')
    parser.add_argument('--rows',type=int,nargs='*',help='rows fitted during peak test, e.g. --rows 3 4, or --rows alone for none')
    parser.add_argument('--pf',type=float,default=40,help='estimated extra capacitance in pF')
    a=parser.parse_args()
    try:
        f=GAMMA*a.mt if a.mt is not None else a.hz
        peak=sweep(a.sweep) if a.sweep is not None else a.peak
        if (peak is not None)!=(a.rows is not None):raise ValueError('Specify both the peak and the rows in use or neither')
        L=infer(peak,a.rows,a.pf) if peak is not None else (6.18056 if a.uh is None else a.uh)
        options=choose(f,L,a.pf)
        print('OFFLINE estimate. No USB activity. Remove both supplies before touching J7.')
        print('Target %.0f Hz, L %.3f uH, stray %.1f pF'%(f,L,a.pf))
        print('With USB at right, row 1 is at bottom, row 6 at top. Bridge across each listed pair only.')
        for _,c,rows,res in options[:3]:
            pins=' + '.join('%d-%d'%(2*r-1,2*r)for r in rows) or 'none'
            print('%4d pF  rows %-15s pins %-32s  %7.0f Hz (%+.0f Hz)'%(c,','.join(map(str,rows))or 'none',pins,res,res-f))
        print('1000 pF fixed is included. Confirm the result by a guarded measurement before proceeding.')
    except (OSError,ValueError,TypeError,KeyError)as e:parser.error(str(e))
if __name__=='__main__':main()
