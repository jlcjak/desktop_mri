"""Audit the two-layer console using native IPC geometry, dimensions in mm.

Use in the verified checkout. The compressed input is a read-only extract, not a
CAD source. A source digest mismatch requires a fresh export. Electromagnetic
fields are not confined to the projected copper or an arbitrary corridor.
"""
from pathlib import Path
from collections import defaultdict, Counter
import csv, gzip, hashlib, json, math
import shapely as sh
import numpy as np
from shapely import Point, LineString, Polygon, box, union_all
home=Path(__file__).resolve().parent
result=home/'results'
data=json.loads(gzip.decompress((home/'data/copper.json.gz').read_bytes()))
provenance=data['provenance']
checkfile=home.parents[1]/provenance['board']
if hashlib.sha256(checkfile.read_bytes()).hexdigest()!=provenance['board_sha256']:
    raise SystemExit('Console changed. Refresh the copper extract before interpreting these results.')
F='F.Cu'
B='B.Cu'
labels={
    'ADC data':['BIT'+str(i) for i in range(8)]+['AD'+str(i) for i in range(8)],
    'ADC clock':['CLK_SRC','ADC_CLK'],
    'USB data':['USB_P','USB_N','/DP','/DM'],
    'Oscillator':['XIN','XOUT','/XTAL'],
    'Flash':['CS','SCK','IO0','IO1','IO2','IO3'],
    'Transmit':['RF_BIT','/TX_IN','/TX_EN'],
    'Receive':['CLIP','/IN1','/IN2','/IN3','OUT1','OUT2','OUT3','/VIN'],
    'Gain and coupling':['/AC1','/AC2','/AC3','/FB1','/FB2','/FB3','/LIM','/TERM'],
    'ADC references':['VRT','VRM','VRB','BIAS'],
    'Control':['RF_ARM','RX_EN','TUNE','G_T','G_A','JACK_N'],
    'Resonator':['TANK','/SEND','/DRIVE']+['/CSEL'+str(i) for i in range(6)],
    'Monitor':['/PEAK','/DIV'],
    'Motor':['M'+str(i) for i in range(1,5)]+['/PH'+str(i) for i in range(1,5)],
    'Gradients':['T_SRC','T_RET','A_SRC','A_RET','/T_MID','/A_MID','/GATE_T','/GATE_A'],
    'Power':['+5V','+1V1','+3V3','+3V3A','VBUS','/DC','/FUSED','/VAMP1','/VAMP2','/VAMP3'],
    'Service':['RESET','/BOOT','SWCLK','SWDIO','LED','/GREEN','/CC1','/CC2']
}
high=list(labels)[:7]
owner={n:f for f,group in labels.items() for n in group}
def via_rows(d=data):
    for n,x,y,diameter,drill in d['vias']:
        yield n,Point(x-75,y-55),diameter,drill
def pads():
    for ref,ps in data['pads'].items():
        for num,n,x,y,w,h in ps:
            if not num:continue
            if data['fp'][ref]['rot']%180:w,h=h,w
            x-=75;y-=55
            yield ref+'.'+num,n,Point(x,y),box(x-w/2,y-h/2,x+w/2,y+h/2)
def traces(d):
    lines={F:defaultdict(list),B:defaultdict(list)}
    thick={F:defaultdict(list),B:defaultdict(list)}
    for n,l,w,x,y,u,v in d['tracks']:
        a=LineString(((x-75,y-55),(u-75,v-55)))
        lines[l][n].append(a)
        thick[l][n].append(a.buffer(w/2,quad_segs=24))
    for group in [lines,thick]:
        for layer,t in group.items():
            group[layer]={n:union_all(gs) for n,gs in t.items()}
    return lines,thick
def cross(d):
    lines,_=traces(d)
    return {n:sorted(q for q,r in lines[B].items() if q!=n and r.intersects(p))
            for n,p in sorted(lines[F].items()) if any(q!=n and p.intersects(r) for q,r in lines[B].items())}
def copper():
    fill=[[Polygon(np.array(o)/1.e6).buffer(0) for o in side] for side in data['plane_nm']]
    ground=[(p,w,h) for n,p,w,h in via_rows() if n=='GND']
    bores=union_all([p.buffer(h/2) for p,w,h in ground])
    # Fill includes via annuli. Ground return openings at plated via holes
    # are subtracted conservatively. Signal pads are outside the ground fill.
    back=union_all(fill[1]).difference(bores)
    front=union_all(fill[0]).difference(bores)
    return front,back,fill,ground
def compact(v):
    if isinstance(v,dict):return {k:compact(i) for k,i in v.items()}
    if isinstance(v,(list,tuple)):return [compact(i) for i in v]
    if isinstance(v,(float,np.floating)):return round(float(v),6)
    return v
def run():
    front,back,fill,ground=copper()
    lines,thick=traces(data)
    backplane=fill[1][0]
    assert len(fill[1])==1 and back.geom_type=='Polygon'
    allnets=set().union(*[x.keys() for x in lines.values()])
    assert allnets==set(owner), (sorted(allnets-set(owner)),sorted(set(owner)-allnets))
    vcount=Counter(n for n,_,_,_ in via_rows())
    def evaluate(nets):
        g=[lines[F][n] for n in nets if n in lines[F]]
        c=union_all(g)
        a=union_all([thick[F][n] for n in nets if n in thick[F]])
        b=union_all([lines[B][n] for n in nets if n in lines[B]])
        hs=[p.distance(gv) for n,p,_,_ in via_rows() if n in nets for gv in [min((q for q,w,h in ground),key=p.distance)]]
        return compact(dict(front_length=c.length,back_length=b.length,via_count=sum(vcount[n] for n in nets),
              centreline_gap=c.difference(back).length,area=a.area,missing_area=a.difference(back).area,
              edge_to_void=a.distance(back.boundary) if a.area and back.covers(a) else 0,
              front_area_over_ground_pct=100*a.intersection(back).area/a.area if a.area else None,
              missing_excluding_ground_drill=a.difference(backplane).area,
              back_gap_length=b.difference(front).length,max_via_to_nearest_ground_via=max(hs,default=None)))
    groups={k:evaluate(v) for k,v in labels.items()}
    for k,i in groups.items():print('%-18s F%8.3f B%7.3f   missing %7.4f mm %7.4f mm²  margin %6.4f mm'%(
        k,i['front_length'],i['back_length'],i['centreline_gap'],i['missing_area'],i['edge_to_void']))
    net={n:evaluate([n]) for n in sorted(owner)}
    # Offset from the return current footprint to nearby breaks in the fill
    # (spreading is not a binary phenomenon). Exclude the GND via bores here.
    gap={}
    for k in high:
        route=union_all([thick[F][n] for n in labels[k]])
        gap[k]={str(w):100*(1-route.buffer(w).difference(backplane).area/route.buffer(w).area)
                for w in [.0,.25,.5,1.51]}
    crossaft=cross(data)
    crossbef=cross(data['first'])
    old={n:p for n,p in crossbef.items() if owner.get(n) in high}
    new={n:p for n,p in crossaft.items() if owner.get(n) in high}
    print('Opposite-side non-ground trace crossings before and after',old,new)
    print('Other crossings',crossaft)
    print('Additional copper over voids',[(n,t['missing_area']) for n,t in net.items() if owner[n] in high and t['missing_area']])
    # Distance between clock, data, and amplifier routes. Track edges only.
    def groupdist(a,b):
        d,n,m=min((thick[F][n].distance(thick[F][m]),n,m) for n in labels[a] if n in thick[F] for m in labels[b] if m in thick[F])
        return {'mm':d,'route1':n,'route2':m}
    clearance={a+' vs '+b:groupdist(a,b) for a,b in [('ADC clock','USB data'),('ADC clock','Receive'),('ADC clock','ADC data'),('Receive','Transmit'),('Receive','Flash'),('Receive','ADC data'),('Receive','Gradients'),('Receive','Motor'),('Receive','Control')]}
    bus={i:net['BIT'+str(i)]['front_length']+net['AD'+str(i)]['front_length'] for i in range(8)}
    spread=max(bus.values())-min(bus.values())
    print('Bus length spread',round(spread,3),' / edges',compact(clearance))
    gpads={}
    for r,n,p,area in pads():
        if n=='GND' and r.startswith('U'):
            gv=min((q for q,w,h in ground),key=p.distance)
            gpads[r]={'hole_centre_mm':p.distance(gv),'point_near_via':[gv.x,gv.y]}
    comps=list(pads())
    margin,reference=min((reg.distance(p)-h/2,ref) for n,p,d,h in via_rows() for ref,net2,pos,reg in comps if n==net2)
    print('Ground',[(r,compact(gpads[r])) for r in gpads if r.startswith(('U9.','U3.'))],'same net hole to pad',margin,reference)
    # USB C ties both orientations on the PCB. Follow J1.A6/A7 and J1.B6/B7
    # separately since total net length includes the tie to the unused pads.
    import networkx as nx
    graph=nx.Graph()
    def vertex(x,y):return round(x,6),round(y,6)
    for n,l,w,x,y,u,v in data['tracks']:
        if n in labels['USB data']:
            graph.add_edge(vertex(x,y),vertex(u,v),weight=math.hypot(x-u,y-v))
    pins={r:vertex(p.x+75,p.y+55) for r,n,p,_ in pads() if n in labels['USB data']}
    for r in ['R3','R4']:
        a,b=pins[r+'.1'],pins[r+'.2']
        graph.add_edge(a,b,weight=math.dist(a,b))
    lengths={}
    for side in ['A','B']:
        p,m=[nx.shortest_path_length(graph,pins['U3.'+src],pins['J1.'+side+target],weight='weight')
            for src,target in [('47','6'),('46','7')]]
        lengths[side]={'D+':p,'D-':m,'difference_mm':abs(p-m),'skew_ps_at_7ps_per_mm':abs(p-m)*7}
    print('USB length excluding package, including resistor span',compact(lengths))
    # Verify both guard widths from the actual pour in the 1.08 mm section.
    guards=[]
    for x in np.linspace(201.85,209.92,101):
        for y,sgn in [(69.55,-1),(71.45,1)]:
            p=Point(x-75,y-55+sgn*.54)
            hit=LineString([p,(p.x,p.y+sgn*3)]).intersection(union_all(fill[0]))
            guards.append(p.distance(hit) if not hit.is_empty else 3.)
    print('Guard min median max',np.percentile(guards,[0,50,100]))
    detail=dict(provenance=provenance,outline_area_mm2=150*90-(4-math.pi)*3**2,
        back_fill_area_mm2=back.area,ground_shape_count=[len(x) for x in fill],
        front_via_counts=[sum(p.distance(face)<w/2 for p,w,h in ground) for face in fill[0]],
        group_summary=groups,net_summary=net,coverage_with_extra_width_on_each_side_pct=gap,
        first_front_vs_back=crossbef,final_front_vs_back=crossaft,
        critical_first=len(old),critical_final=len(new),track_separations=clearance,
        lane_lengths_no_resistor_mm=bus,ADC_data_spread_mm=spread,
        usb_to_connector_mm=lengths,main_guard_min_median_max_mm=np.percentile(guards,[0,50,100]).tolist(),
        gnd_vias=len(ground),same_net_min_drill_edge_to_pad={'reference':reference,'margin_mm':margin},
        closest_ground_via_to_pin=gpads)
    (result/'return-paths.json').write_text(json.dumps(compact(detail),indent=2)+'\n')
    with (result/'return-paths.csv').open('w',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(['group','net']+list(next(iter(net.values()))))
        for n,i in net.items():w.writerow([owner[n],n]+list(i.values()))
    assert not new and min(detail['front_via_counts'])>0
    return detail
if __name__=='__main__':run()
