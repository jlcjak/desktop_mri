"""FDM preview using an isolated PrusaSlicer profile. No printer machine code is kept.
Run with prusa-slicer on PATH. Only the STL files exported by SolidCraft are used.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, re, subprocess, csv, argparse, json, math
from collections import defaultdict
root=Path(__file__).resolve().parents[2]
args='--threads 6 --nozzle-diameter 0.4 --filament-diameter 1.75 --filament-density 1.27 --layer-height 0.2 --first-layer-height 0.2 --perimeters 4 --top-solid-layers 5 --bottom-solid-layers 5 --fill-density 35% --fill-pattern gyroid --elefant-foot-compensation 0.12 --extrusion-width 0.45 --external-perimeter-extrusion-width 0.42 --first-layer-extrusion-width 0.45 --perimeter-generator arachne --skirts 0 --bed-shape 0x0,220x0,220x220,0x220 --perimeter-speed 38 --external-perimeter-speed 26 --infill-speed 64 --filament-max-volumetric-speed 8'.split()
quantities=dict(carrier_end=2,carrier_centre=2,retainer=4,stand=2,bridge_sleeve=4,middle_spacer=4,
    outer_spacer=8, motor_plate=1, rotor=1,cap=1,drive=1,former=1,board_post=4,
    fit_tile=1,fit_plug=1,loading_mask=1,rf_guard=1,caddy=2)
brims={'bridge_sleeve':6,'rotor':6,'drive':8,'former':6,'middle_spacer':3,'outer_spacer':3,'board_post':3,'caddy':8}
dense={'rotor','drive','cap','board_post','middle_spacer','outer_spacer','bridge_sleeve'}
guard_support=('--support-material --support-material-buildplate-only --support-material-style snug '
    '--support-material-threshold 25 --support-material-xy-spacing .35 --support-material-contact-distance .2 '
    '--support-material-interface-layers 3 --support-material-interface-spacing .15').split()
def geometry_log(gcode):
    # Length of uninterrupted extrusion subsegments tagged as a bridge. Ground truth depends on the slicer.
    typ='unknown';ext=0;x=y=0;z=0;layers=0;longest=0;extras={}
    across=0;allpaths=defaultdict(float)
    for line in gcode.splitlines():
        if line.startswith(';LAYER_CHANGE'):layers+=1
        if line.startswith(';TYPE:'):typ=line[6:];across=0
        if line.startswith('G92 E'):ext=float(line[5:].split()[0])
        if not line.startswith(('G1 ','G0 ')):continue
        d={t[0]:float(t[1:]) for t in line.split(';')[0].split()[1:] if t[0] in 'EXYZ'}
        u,v,w,e=(d.get('X',x),d.get('Y',y),d.get('Z',z),d.get('E',ext))
        if e>ext and w==z:
            length=math.hypot(u-x,v-y)
            allpaths[typ]+=length
            if 'bridge infill' in typ.lower() and length>longest:
                longest=length
                extras=dict(x=x,y=y,z=z,dx=round(u-x,2),dy=round(v-y,2))
        x,y,z,ext=u,v,w,e
    assert layers and allpaths['External perimeter']>0
    return layers,round(longest,3),extras,{t:round(d) for t,d in allpaths.items()}
def bead_check(program,path,step,overlap):
    log=subprocess.check_output([program,path,str(step),str(overlap)],text=True)
    stats={}
    for r in csv.DictReader(log.splitlines()):
        key=r.pop('type')
        stats[key]={k:float(v) for k,v in r.items()}
    return dict(sample_interval_mm=step,min_bead_overlap_mm=overlap,
             max_run_mm=round(max(t['longest_mm'] for t in stats.values()),3),
             max_chord_mm=round(max(t['max_chord_mm'] for t in stats.values()),3),
             max_wall_run_mm=round(max(t['longest_mm'] for k,t in stats.items() if 'perimeter' in k.lower()),3),
             by_feature=stats)
def preview(stl,tmp):
    name=stl.stem;path=tmp/(name+'.gcode')
    def run(*a):
        p=subprocess.run(['prusa-slicer','--datadir',str(tmp),*a,stl],capture_output=True,text=True)
        if p.returncode:raise ValueError((p.stderr+' '+p.stdout)[-500:])
        return p.stdout+p.stderr
    info=run('--info')
    metrics=dict(re.findall(r'^([a-z0-9_]+)\s*=\s*(\S+)',info,re.M))
    assert metrics['manifold']=='yes' and metrics['number_of_parts']=='1',info
    assert max(float(metrics[k]) for k in ['size_x','size_y','size_z'])<=218
    opt=args.copy()
    if name in dense:opt[opt.index('35%')]='85%'
    if name=='rf_guard':opt+=guard_support
    brim=brims.get(name,0)
    if brim:opt+=['--brim-width',str(brim)]
    out=run(*opt,'--export-gcode','-o',str(path))
    code=path.read_text()
    layers,bridge,place,paths=geometry_log(code)
    match=re.search(r'filament used \[g\] = ([0-9.]+)',code)
    wt=float(match[1])
    secs=sum(int(n)*{'h':3600,'m':60,'s':1}[u] for n,u in re.findall(r'(\d+)([hms])',re.search(r'estimated printing time \(normal mode\) = (.*)',code)[1]))
    assert wt>0 and secs>0
    log=[l for l in out.splitlines() if re.search(r'error|warning|floating',l,re.I)]
    bead=bead_check(tmp/'bead',path,.064,.06)
    fine=bead_check(tmp/'bead',path,.032,.06)
    strict=bead_check(tmp/'bead',path,.064,.115)
    assert all(t['layers']==layers for t in bead['by_feature'].values())
    row=dict(part=name,quantity=quantities[name],X=round(float(metrics['size_x']),2),Y=round(float(metrics['size_y']),2),
        Z=round(float(metrics['size_z']),2),infill_pct=85 if name in dense else 35,brim_mm=brim,layers=layers,
        longest_tagged_bridge_mm=bridge,unsupported_run_mm=fine['max_run_mm'],unsupported_chord_mm=fine['max_chord_mm'],
        unsupported_wall_mm=fine['max_wall_run_mm'],stricter_run_mm=strict['max_run_mm'],
        one_g=wt,one_min=round(secs/60,1),total_g=round(wt*quantities[name],1),
        total_hr=round(secs*quantities[name]/3600,2),warnings=len(log))
    record=dict(sha256=hashlib.sha256(stl.read_bytes()).hexdigest(),profile=opt,mesh=metrics,bridge=place,
                support=dict(main=fine,coarse=bead,stricter=strict),paths_mm=paths,warnings=log,row=row)
    if name=='rf_guard':
        run(*args,'--export-gcode','-o',str(path))
        record['support']['unassisted']=bead_check(tmp/'bead',path,.032,.06)
    return record
def run(folder,partial):
    folder=Path(folder)
    data={};out=root/'extra/engineering/results'
    if set(p.stem for p in folder.glob('*.stl'))!=set(quantities) and not partial:
        raise ValueError('Check missing/extra parts: '+str(set(p.stem for p in folder.glob('*.stl'))^set(quantities)))
    with TemporaryDirectory() as temp:
        subprocess.run(['c++','-std=c++17','-Wall','-O3',Path(__file__).with_name('bead_support.cpp'),'-o',Path(temp)/'bead'],check=True)
        for stl in sorted(folder.glob('*.stl')):
            r=preview(stl,Path(temp))
            print(stl.stem,r['row']['one_g'],r['row']['total_hr'],r['row']['longest_tagged_bridge_mm'],r['warnings'],flush=True)
            data[stl.stem]=r
    (out/'slices.json').write_text(json.dumps(data,indent=2)+'\n')
    rows=[d['row'] for d in data.values()]
    with (out/'slices.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
    print({k:round(sum(r[k] for r in rows),2) for k in ('quantity','total_g','total_hr','warnings')})
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--partial',action='store_true')
    run(root/'mfg/print',p.parse_args().partial)

