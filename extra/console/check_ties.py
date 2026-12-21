#!/usr/bin/env python3
"""Check all four actual corner lengths with the motor bridge and spacers installed.
Run empty, free of magnets. Dimensions in millimetres. A conservative fit gate,
not a calculation of safe load, torque or long-term creep.
"""
from pathlib import Path
import math,csv,argparse
FIELDS=['corner','rod','stack','rear_washer','front_washer','rear_nut','front_nut']
def margin(rod,stack,rear_washer,front_washer,rear_nut,front_nut):
    return rod-stack-rear_washer-front_washer-rear_nut-front_nut
def run(path,allowance=.20):
    if not (0<=allowance<=2):raise ValueError('Check the total measurement allowance')
    with Path(path).open(encoding='utf-8-sig',newline='')as f:
        rows=list(csv.DictReader(f))
    if len(rows)!=4 or {r['corner']for r in rows}!={'UL','UR','LL','LR'}:raise ValueError('Record four distinct corners')
    ok=True
    for row in rows:
        try:measurements=[float(row[k])for k in FIELDS[1:]]
        except (KeyError,ValueError)as e:raise ValueError('Fill in the six dimensions in mm for every corner')from e
        for key,x,lo,hi in zip(FIELDS[1:],measurements,[180,175,.18,.18,2,2],[220,203,2.,2.,5.,5.]):
            if not (lo<=x<=hi):raise ValueError(f'Check {row["corner"]}, {key} {x} mm')
        a=margin(*measurements)
        tip=(a-allowance)/2
        good=tip>=.6999999
        print(row['corner'],'balanced usable tip %.2f mm per end, minimum rod %.2f mm'%
              (tip,measurements[0]-a+1.4+allowance),'LENGTH OK' if good else 'HOLD')
        ok=ok and good
    print('Confirm complete thread engagement, one full clean thread visible beyond each nut, equal spacer lengths, running gaps and free motion.' if ok else 'Do not squeeze the stack or omit hardware. Match the rods and spacers, then repeat the dry fit.')
    return ok
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('csv',type=Path,help='measured copy of ties.csv')
    a.add_argument('--allowance',type=float,default=.2,help='total measurement uncertainty per rod, mm')
    try:
        args=a.parse_args()
        raise SystemExit(0 if run(args.csv,args.allowance)else 1)
    except (OSError,ValueError) as err:a.error(str(err))

