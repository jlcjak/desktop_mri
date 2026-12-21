#!/usr/bin/env python3
"""Compare five signed Hall measurements. No connection to the instrument.

All readings in mT. Use +X from the cap for every measurement. Use the same
probe and scale on individual restrained trays (at the centre in their own
magnet plane) and the completed assembly (at the final sample centre).
A sign or consistency check cannot establish safe assembly, single-cube
polarity, homogeneity or an NMR line. See field-check.pdf for limitations.
"""
import argparse,math
from statistics import median
# mT, exact finite cuboids in the saved assembly. Ratio cancels a common
# multiplicative gain error. Check the probe independently for absolute scale.
ALONE=(21.3580554251,14.6689061226,14.6689061226,21.3580554251)
CONTRIBUTION=(5.2196399774,12.8240392754,12.8240392754,5.2196399774)
GAMMA=42577.478
def compare(trays,centre):
    if len(trays)!=4 or any(not math.isfinite(v)or v<=0 or v>100 for v in [*trays,centre]):
        raise ValueError('Need four signed isolated readings and one centre reading in positive mT. Check polarity, units and probe orientation. Keep the fixture in place.')
    ratios=[v/t for v,t in zip(trays,ALONE)]
    common=median(ratios)
    predicted=sum(v*w for v,w in zip(ratios,CONTRIBUTION))
    residual=centre/predicted-1
    flags=[]
    for i,r in enumerate(ratios,1):
        if abs(r/common-1)>.05: flags.append(f'Tray {i} is more than 5% from the common scale. Check type, position, poles and probe.')
    if abs(residual)>.06:flags.append('Centre field differs by over 6%. Check tray orientation, stack order, probe and nearby metal.')
    if not 1100000<=centre*GAMMA<=2000000:flags.append('Field estimate outside firmware range. Check units, scale and pole assignment.')
    return dict(predicted_mT=predicted,residual_pct=100*residual,estimated_Hz=centre*GAMMA,flags=flags)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trays',nargs=4,type=float,metavar='TRAY',help='isolated mT in motor to cap order')
    parser.add_argument('centre',type=float,help='mT at final sample centre')
    args=parser.parse_args()
    try: result=compare(args.trays,args.centre)
    except ValueError as ex:parser.error(str(ex))
    print('Offline check. Predicted %.2f mT, observed %.2f mT, deviation %+.2f%%.'%(result['predicted_mT'],args.centre,result['residual_pct']))
    if result['flags']:
        for flag in result['flags']:print('HOLD',flag)
        return 1
    print('No gross mismatch detected. Individual poles and uniformity remain unverified.')
    print('Approximate proton frequency from the entered reading %.3f MHz. Locate the line by measurement.'%(result['estimated_Hz']/1e6))
    return 0
if __name__=='__main__':raise SystemExit(main())
