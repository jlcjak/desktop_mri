"""Fit top-side placement coordinates to the manufacturer's catalog terminals.

Input component and PCB coordinates are x-right, y-down in mm. CPL coordinates
are x-right, y-up in mm, angles positive counterclockwise. Use absolute KiCad
origins for both Gerbers and placement, so no board-origin offset is needed.

This is a candidate placement for the catalog coordinate conventions. The
assembly platform's production model may use a different local origin or auto-
rotation. Use the actual Gerber/placement overlay for final release.
"""
import json,math,hashlib,csv
from pathlib import Path
from statistics import mean

DIR=Path(__file__).parent
DATA=DIR/'data'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def turn(x,y,angle):
    v=[(x,-y),(y,x),(-x,y),(-y,-x)]
    if angle%90:raise ValueError(angle)
    return v[(angle//90)%4]
def midpoint(points):
    return tuple((min(b)+max(b))/2 for b in zip(*points))
def placement(ref,code,geometry,pads,anchor):
    cat=geometry['pads']
    if code=="C2040":
        # Four aperture-only pads subdivide the thermal pad stencil.
        assert len([p for p in pads if p[1]==p[8]==""])==4
        pads=[p for p in pads if p[8]]
    # Uniquely map the combined contacts and unnumbered holes of the USB socket.
    # USB shield contacts and pegs set the effective centre. Long SMT land
    # lengths differ across CAD libraries. Align the four stakes first.
    dest={}
    for n,z in enumerate(pads):
        _,pin,net,x,y,w,h,ang,layer,shape=z
        if code=='C165948':
            if pin=='SH':pin=('1' if x<220 else '2') if y<70.5 else ('4' if x<220 else '3')
            elif pin=='':pin='NP1' if y>70.5 else 'NP2'
        if code=='C318884':
            # TS-1187A top view. A/B one side, C/D the opposite side.
            pin=str(1+(x>anchor[0])+2*(y> -anchor[1]))
        if pin in dest:raise AssertionError((ref,'nonunique board contacts',pin))
        if ang%90:raise AssertionError((ref,ang))
        if int(ang)%180:w,h=h,w
        dest[pin]=(x,-y,w,h,net)
    if code=='C165948':
        for k,r in {'A1B12':('A1','B12'),'B1A12':('B1','A12'),'A4B9':('A4','B9'),'B4A9':('B4','A9')}.items():
            f,g=map(dest.pop,r)
            assert f==g,(r,f,g)
            dest[k]=f
        cat=cat+[[f'NP{j+1}',x,y,d,d,'plastic locator']for j,(x,y,d) in enumerate(geometry['holes'])]
    assert {q[0]for q in cat}==set(dest),(ref,code,set(dest)-{q[0]for q in cat},{q[0]for q in cat}-set(dest))
    if ref.startswith('D') and ref!='D1':
        assert any(p=='1'and name=='K'for p,*_,name in cat),(ref,cat)
    def score(angle):
        origin=[turn(x,y,angle)for _,x,y,*_ in cat]
        where=[dest[p][:2]for p,*_ in cat]
        if code=='C165948':
            # Use shell tabs for location. The insulating bosses must also fit.
            pairs=[(u,v)for (p,*_),u,v in zip(cat,origin,where) if p in {'1','2','3','4'}]
            x,y=[mean(b-a for a,b in zip(u,v)) for u,v in zip(zip(*[r[0] for r in pairs]),zip(*[r[1] for r in pairs]))]
        else:
            # A bounding-box centre avoids weighting the 2:1 sides of SOT-23.
            cut=midpoint(origin)
            x,y=[v-u for u,v in zip(cut,midpoint(where))]
        probes=[]
        for (pad,_,__,sw,sh,name),(sx,sy),(dx,dy) in zip(cat,origin,where):
            if angle%180:sw,sh=sh,sw
            bw,bh,net=dest[pad][2:]
            ex,ey=(sx+x-dx),(sy+y-dy)
            ovx=max(0.,min(sw,bw,(sw+bw)/2-abs(ex)))
            ovy=max(0.,min(sh,bh,(sh+bh)/2-abs(ey)))
            probes.append([pad,net,dx,dy,bw,bh,sx+x,sy+y,sw,sh,math.hypot(ex,ey),ovx*ovy/min(sw*sh,bw*bh)])
        return (sum(q[-2]**2 for q in probes)/len(probes))**.5,angle,x,y,probes
    fits=sorted(score(a)for a in [0,90,180,270])
    rms,a,x,y,probes=fits[0]
    raw=int(anchor[2])%360
    # Unpolarized pairs are electrically symmetric. Either direction is valid.
    if ref[0] in 'RCF':
        assert raw%180==a%180,(ref,raw,a)
        if raw!=a:raise ValueError((ref,'passive numbering differs',raw,a))
    assert fits[1][0]>rms+.1,(ref,fits[1][:2],rms)
    # Numerical gates on matching locally modelled land patterns, not a
    # tolerance on the placement equipment. Check every contact separately.
    maxerr=max(q[-2]for q in probes)
    ov=min(q[-1]for q in probes)
    if code=='C165948':
        for q in probes:
            if q[0] in ('NP1','NP2'):assert q[-2]<.04,q
            elif q[0] in ('1','2','3','4'):assert q[-2]<.012,q
            else:assert abs(q[3]-q[7])<=.061,q
    if any(p[8]=='*.Cu'for p in pads) and code!='C165948':assert maxerr<.085,(ref,code,maxerr)
    if maxerr>.38 or ov<.6:raise ValueError((ref,code,maxerr,ov))
    return dict(ref=ref,code=code,model=geometry['mpn'],catalog=geometry['footprint'],
        x_mm=round(x,5),y_mm=round(y,5),ccw_deg=a,kicad_x_mm=anchor[0],kicad_y_mm=anchor[1],
        kicad_ccw_deg=raw,correction_deg=(a-raw+180)%360-180,
        rms_centre_mm=round(rms,5),max_centre_mm=round(maxerr,5),
        min_rect_overlap_vs_smaller=round(ov,5),next_best_rms_mm=round(fits[1][0],5)),probes

def evaluate(n,board,rows,pp):
    src=DATA/(n+'-pads.json')
    lib=DATA/'placement-parts.json'
    geo=json.loads(src.read_text())
    if geo['board_sha256']!=sha(board):raise ValueError('Re-extract pads from KiCad for the current board')
    parts=json.loads(lib.read_text())['parts']
    details={r['Ref']:r for r in rows}
    ledger=[]
    contacts=[]
    for p in pp:
        ref=p['Designator']
        raw=[float(p[k])for k in ('Mid X','Mid Y','Rotation')]
        v,bx,by,ba,layer=geo['placements'][ref]
        assert p['Layer']=='T'and layer=='F.Cu'
        assert max(abs(raw[0]-bx),abs(raw[1]+by),abs((raw[2]-ba+180)%360-180))<1e-4
        sku=details[ref]['LCSC']
        assert details[ref]['MPN']==parts[sku]['mpn'],(sku,ref)
        pads=[q for q in geo['pads'] if q[0]==ref]
        record,probes=placement(ref,sku,parts[sku],pads,raw)
        ledger.append(record)
        contacts.extend([[ref,sku,*[round(x,6)if type(x)==float else x for x in q]] for q in probes])
    return ledger,contacts

def save_placement(n,board,rows,pp,out):
    ledger,contacts=evaluate(n,board,rows,pp)
    check=out/'verification'
    with (out/(n+'-CPL.csv')).open('w',newline='')as f:
        c=csv.writer(f)
        c.writerow(['Designator','Mid X','Mid Y','Layer','Rotation'])
        c.writerows([[p['ref'],format(p['x_mm'],'.5f'),format(p['y_mm'],'.5f'),'T',p['ccw_deg']] for p in ledger])
    with (check/'placement-rotations.csv').open('w',newline='')as f:
        c=csv.DictWriter(f,fieldnames=ledger[0].keys());c.writeheader();c.writerows(ledger)
    with (check/'terminal-check.csv').open('w',newline='')as f:
        c=csv.writer(f)
        c.writerow(['ref','code','catalog_pin','net','board_x','board_y','board_w','board_h','catalog_x','catalog_y','catalog_w','catalog_h','delta_mm','rect_overlap_vs_smaller'])
        c.writerows(contacts)
    print(n,len(ledger),'parts',len(contacts),'catalog features',sum(p['correction_deg']!=0 for p in ledger),'rotation corrections')
if __name__=='__main__':
    root=DIR.parents[1]
    for n in ('console','gradient'):
        raw=root/'mfg'/n/'verification'
        at=lambda p:list(csv.DictReader((raw/(p+'.csv')).open(encoding='utf-8-sig')))
        ret,_=evaluate(n,root/'boards'/n/(n+'.kicad_pcb'),at('components'),at('anchors'))
        for p in ret:
            if p['ref'][0] not in 'CR':
                print(*[p[k]for k in ('ref','x_mm','y_mm','ccw_deg','correction_deg','max_centre_mm','min_rect_overlap_vs_smaller')])
