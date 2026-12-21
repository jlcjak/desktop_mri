"""Second, forward-only check of the shipped CSV (no fitter import).

Rebuild all contact positions from catalog-local X/Y, the *serialized* CPL
and signed top-side rotations. Compare to the individual copper/NPTH pads.
Unpolarized devices are checked too. Absolute placement and reorientation
by the actual assembly service still have to be confirmed in its viewer.
"""
from pathlib import Path
import math,cmath,csv,json,hashlib
from collections import Counter
import os
D=Path(__file__).resolve().parent
R=D.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open(encoding="utf-8-sig",newline="")as f:return list(csv.DictReader(f))

# Pin functions at the mating face except where a solder terminal is named.
# For the USB-C receptacle, DP/DM pairs on both plug orientations are required.
EXPECTED={
 'J1':{'A1B12':'GND','A4B9':'VBUS','A5':'/CC1','A6':'/DP','A7':'/DM','B1A12':'GND','B4A9':'VBUS','B5':'/CC2','B6':'/DP','B7':'/DM'},
 'J2':'/DC GND GND',
 'J3':'T_SRC /T_MID A_SRC /A_MID',
 'J4':'/T_MID T_RET A_RET /A_MID',
 'J5':'/PH1 /PH2 /PH3 /PH4 +5V',
 'J6':'/SEND TANK',
 'J7':' '.join('/CSEL'+str(i)+' GND' for i in range(6)),
 'U1':'VBUS GND VBUS NC +3V3',
 'U2':'VBUS GND RX_EN NC +3V3A',
 'U3':{1:'+3V3',2:'CLK_SRC',3:'BIT0',11:'BIT7',12:'RF_BIT',13:'RF_ARM',14:'G_T',15:'G_A',16:'JACK_N',17:'RX_EN',
       19:'GND',20:'XIN',21:'XOUT',22:'+3V3',23:'+1V1',26:'RESET',27:'M4',30:'M1',42:'+3V3',43:'+3V3',44:'+3V3',45:'+1V1',46:'USB_N',47:'USB_P',48:'+3V3',49:'+3V3',50:'+1V1',51:'IO3',52:'SCK',53:'IO0',54:'IO2',55:'IO1',56:'CS',57:'GND'},
 'U4':'CS IO1 IO2 GND IO0 SCK IO3 +3V3',
 'U5':'+5V /TX_IN /TX_EN GND GND /DRIVE /DRIVE +5V',
 'U9':'+3V3A GND VRT +3V3A GND /VIN GND GND VRM VRB GND +3V3A AD7 AD6 AD5 AD4 GND +3V3A AD3 AD2 AD1 AD0 GND ADC_CLK',
 'U10':'M1 M2 M3 M4 GND GND GND GND +5V NC NC NC /PH4 /PH3 /PH2 /PH1',
 'D1':'/DM GND /DP /DP VBUS /DM',
 'D2':'GND /GREEN','D3':'/PEAK /DIV','D4':'CLIP GND','D5':'+5V T_RET','D6':'+5V A_RET','D7':'GND CLIP',
 'Y1':'XIN GND /XTAL GND','Q1':'GND +5V /FUSED','Q2':'+5V GND JACK_N','Q3':'/GATE_T GND T_RET','Q4':'/GATE_A GND A_RET',
 'SW1':'/BOOT /BOOT GND GND','SW2':'RESET RESET GND GND',
 'F1':'/DC /FUSED',
 **{'U'+str(5+j):f'OUT{j} GND /IN{j} /FB{j} /VAMP{j}'for j in (1,2,3)}}
def mapped(pin,code,pins):
    if code=='C165948':
        return {'1':['SH'],'2':['SH'],'3':['SH'],'4':['SH'],'NP1':[''],'NP2':[''],'A1B12':['A1','B12'],'A4B9':['A4','B9'],'B1A12':['B1','A12'],'B4A9':['B4','A9']}.get(pin,[pin])
    if code=='C318884':
        return ['1'if pin in ('1','2')else '2']
    return [pin]

def audit(n,override=None):
    board=R/'boards'/n/(n+'.kicad_pcb')
    out=R/'mfg'/n
    data=D/'data'/(n+'-pads.json')
    pads=json.loads(data.read_text())
    assert pads['board_sha256']==sha(board)
    parts=D/'data'/'placement-parts.json'
    lib=json.loads(parts.read_text())['parts']
    bom=out/(n+'-BOM.csv')
    cpl=out/(n+'-CPL.csv')
    positions=read(cpl)
    refPart={}
    for row in read(bom):
        sku=row['LCSC Part #']
        assert lib[sku]['mpn']==row['MPN']
        refs=row['Designator'].split(',')
        assert int(row['Quantity'])==len(refs)
        for ref in refs:
            assert ref not in refPart
            refPart[ref]=sku
    assert {row['Designator']for row in positions}==set(refPart)
    assert len(positions)==len(refPart)==(152 if n=='console'else 1)
    if override is not None:override(positions)
    count=0
    special=0
    least=1.
    error=0.
    unique=0
    details={}
    for row in positions:
        ref=row['Designator']
        sku=refPart[ref]
        assert row['Layer']=='T'
        angle=int(row['Rotation'])
        assert angle in (0,90,180,270)
        pos=complex(float(row['Mid X']),float(row['Mid Y']))
        rotor=cmath.rect(1,math.radians(angle))
        plane=[b for b in pads['pads'] if b[0]==ref and b[8]]
        expected=EXPECTED.get(ref,{})if n=='console'else 'T_IN T_OUT A_IN A_OUT'
        if type(expected)==str:
            expected=dict(enumerate(expected.split(),1))
        expected={str(k):v for k,v in expected.items()}
        carriers=list(lib[sku]['pads'])
        if sku=='C165948':
            carriers+= [[f'NP{j+1}',x,y,d,d,'plastic locator']for j,(x,y,d) in enumerate(lib[sku]['holes'])]
        contacts=[]
        for pin,x,y,w,h,func in carriers:
            z=pos+rotor*complex(x,-y)
            if angle in (90,270):w,h=h,w
            for number in mapped(pin,sku,plane):
                cand=[b for b in plane if b[1]==number]
                assert cand,(ref,number)
                b=min(cand,key=lambda q: abs(z-complex(q[3],-q[4])))
                nearest=min(abs(z-complex(q[3],-q[4]))for q in plane)
                plane.remove(b)
                diff=z-complex(b[3],-b[4])
                assert abs(diff)-nearest<1e-6,(ref,pin,'wrong closest contact',abs(diff),nearest)
                sx,sy=(b[5],b[6]) if b[7]%180==0 else (b[6],b[5])
                # Check land containment per dimension. Small rounding in a
                # catalog and actual fillet shape are separate DFM questions.
                px=min(z.real+w/2,b[3]+sx/2)-max(z.real-w/2,b[3]-sx/2)
                py=min(z.imag+h/2,-b[4]+sy/2)-max(z.imag-h/2,-b[4]-sy/2)
                assert min(px,py)>0,(ref,pin,px,py)
                ratio=px*py/min(w*h,sx*sy)
                assert ratio>.60 and abs(diff)<.38,(ref,pin,ratio,abs(diff))
                if ref.startswith('J') and sku!='C165948':assert abs(diff)<=.081,(ref,pin)
                if pin.startswith('NP'):assert abs(diff)<.04
                if number=='SH':assert abs(diff)<.012
                if pin in expected:
                    net='NC' if b[2].startswith('unconnected-')else b[2]
                    assert net==expected[pin],(ref,pin,net,expected[pin])
                    special+=1
                least=min(least,ratio)
                error=max(error,abs(diff))
                contacts.append([pin,b[2],b[3],b[4],sx,sy,z.real,-z.imag,w,h,func,round(abs(diff),5)])
                count+=1
            unique+=1
        assert not plane,(ref,plane)
        assert not set(expected)-{q[0]for q in contacts}
        details[ref]=dict(sku=sku,mpn=lib[sku]['mpn'],angle=angle,x=pos.real,y=-pos.imag,pads=contacts)
    report=dict(board=n,inputs={p.name:sha(p)for p in (board,bom,cpl,data,parts)},components=len(positions),
          unique_features=unique,matched_board_entries=count,explicit_net_checks=special,
          min_rect_overlap=round(least,6),largest_center_offset_mm=round(error,6),
          note='Forward check against catalog lands only. The factory overlay and final assembly approval are pending.')
    return report,details
def tamper(n,ref):
    def edit(rows):
        line=next(r for r in rows if r['Designator']==ref)
        line['Rotation']=str((int(line['Rotation'])+180)%360)
    try:audit(n,edit)
    except AssertionError:return True
    raise AssertionError('A deliberately reversed component passed '+ref)
if __name__=='__main__':
    assert __debug__,'Run without -O'
    res={}
    for n in ('console','gradient'):
        v,q=audit(n)
        v['deliberate_180deg_errors_detected']=[ref for ref in q if ref[0] in 'UJDYQ' and tamper(n,ref)]
        print(n,v['unique_features'],v['matched_board_entries'],v['explicit_net_checks'],v['min_rect_overlap'],v['largest_center_offset_mm'],len(v['deliberate_180deg_errors_detected']))
        res[n]=v
    (D/'results'/'placement-audit.json').write_text(json.dumps(res,indent=2)+'\n')

