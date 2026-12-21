"""Print bed layouts only. PrusaSlicer places unmodified SolidCraft STLs.

Each 3MF contains model instances at 100% scale. There is deliberately no
machine profile or G-code in the kit. A local sliced preview uses the same
parameters as slice_check.py and is discarded after the checks.
"""
from pathlib import Path
import tempfile,subprocess,re,hashlib,zipfile,math,csv,json
from collections import Counter
import xml.etree.ElementTree as ET
import numpy as np
from slice_check import root,brims,quantities,guard_support,dense,args
import concurrent.futures
FILES=root/'mfg/print'
CHECK=root/'extra/engineering/results'
OUT=root/'extra/print'
RECORD=json.loads((CHECK/'slices.json').read_text())
def one(n):return [(n,110,110)]
def grid(names,xs,ys):
    pts=[(x,y)for y in ys for x in xs]
    assert len(pts)==len(names)
    return [(n,*p)for n,p in zip(names,pts)]
JOBS=[
('01-gauges','natural',1,[('fit_tile',91,110),('fit_plug',154,110)]),
('02-stand','natural',2,one('stand')),
('03-end-tray','natural',2,one('carrier_end')),
('04-centre-tray','natural',2,one('carrier_centre')),
('05-motor-plate','natural',1,one('motor_plate')),
('06-former','natural',1,one('former')),
('07-insert-pair','natural',1,[('caddy',110,y)for y in [88,132]]),
('08-lid','green',4,one('retainer')),
('09-spacers','green',1,grid(['outer_spacer']*8+['middle_spacer']*4+['board_post']*4,[65,95,125,155],[65,95,125,155])),
('10-barrel-and-sleeves','green',1,one('rotor')+grid(['bridge_sleeve']*4,[70,150],[70,150])),
('11-drive','green',1,one('drive')),
('12-cap','green',1,one('cap')),
('13-guard','green',1,one('rf_guard')),
('14-loading-mask','green',1,one('loading_mask'))]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def analyze(bed,items,info,brim):
    results=[];gap=999.;edge=999.
    with zipfile.ZipFile(bed) as f:
        assert not f.testzip()
        assert 'Metadata/Slic3r_PE.config' not in f.namelist()
        assert not any('gcode' in x.lower()for x in f.namelist())
        doc=ET.fromstring(f.read('3D/3dmodel.model'))
        assert doc.attrib['unit']=='millimeter'
        manifest=ET.fromstring(f.read('Metadata/Slic3r_PE_model.config'))
        names={e.get('id'):e.find("./metadata[@key='name']").get('value') for e in manifest.findall('object')}
        rows=doc.findall('.//{*}item')
        meshes=re.split(r'^\[[^\n]+?\]$',info,flags=re.M)[1:]
        assert len(rows)==len(items)==len(meshes)==len(names)
        for ent,section,(n,x,y) in zip(rows,meshes,items):
            assert ent.attrib.get('printable','1')=='1'
            key=ent.attrib['objectid']
            mat=np.array([float(v)for v in ent.attrib['transform'].split()]).reshape(4,3)
            assert np.allclose(mat[:3],np.eye(3))
            assert names[key]==n+'.stl',(names[key],n)
            m={k:v for k,v in re.findall(r'^(\w+)\s*=\s*(\S+)',section,re.M)}
            orig=RECORD[n]['mesh']
            assert m['manifold']=='yes' and m['number_of_parts']=='1'
            assert m['number_of_facets']==orig['number_of_facets']
            assert abs(float(m['volume'])/float(orig['volume'])-1)<5.e-5
            size=np.array([float(m['size_'+t])for t in 'xyz'])
            assert np.max(abs(size-[float(orig['size_'+t])for t in 'xyz']))<.001
            low=np.array([float(m['min_'+t])for t in 'xyz'])+mat[3]
            high=low+size
            center=(low+high)*.5
            assert np.allclose([*center[:2],low[2]],[x,y,0],atol=.001),(n,center,low)
            assert high[2]<130
            edge=min(edge,*low[:2]-brim,*(220.-high[:2]-brim))
            for obj in results:
                d=np.maximum(low[:2]-obj['hi'][:2],np.array(obj['lo'][:2])-high[:2])
                gap=min(gap,np.linalg.norm(np.maximum(0,d))-2*brim)
            results.append(dict(name=n,lo=low.tolist(),hi=high.tolist(),triangles=int(m['number_of_facets'])))
    assert gap>5 and edge>10,(gap,edge)
    return results,round(float(edge),3),round(float(gap),3)if len(items)>1 else None
def check_gcode(code):
    # Every extruding XY move must fit the nominal bed with a margin.
    last=np.array([0.,0.,0.,0.]);extent=[]
    for line in code.splitlines():
        if line.startswith('G92 E'):
            last[3]=float(line[5:].split()[0])
            continue
        if not line.startswith(('G1 ','G0 ')):continue
        pos=last.copy()
        for v in line.partition(';')[0].split()[1:]:
            if v[:1] in 'XYZE':pos['XYZE'.index(v[0])]=float(v[1:])
        if pos[-1]>last[-1] and (pos[0]!=last[0]or pos[1]!=last[1]):
            extent.extend((last[:3],pos[:3]))
        last=pos
    a=np.array(extent)
    lo,hi=a.min(0),a.max(0)
    assert len(a)>10 and lo[2]>=.19 and np.all(lo[:2]>8) and np.all(hi[:2]<212)and hi[2]<131,(lo,hi)
    return dict(toolpath_min=lo.tolist(),toolpath_max=hi.tolist())
def make(job):
    stem,color,count,items=job
    grams=sum(RECORD[n]['row']['one_g']for n,x,y in items)
    heights=[RECORD[n]['row']['Z']for n,x,y in items]
    brim,fill,support=next(iter({(brims.get(n,0),85 if n in dense else 35,n=='rf_guard')for n,x,y in items}))
    assert all((brims.get(n,0),85 if n in dense else 35,n=='rf_guard')==(brim,fill,support)for n,x,y in items)
    with tempfile.TemporaryDirectory()as d:
        path=Path(d)
        def run(*options):
            tool=['prusa-slicer','--datadir',d,*options]
            p=subprocess.run(tool,cwd=d,capture_output=True,text=True)
            if p.returncode!=0:raise ValueError((stem,p.returncode,p.stdout[-300:],p.stderr[-300:]))
            return p.stdout+p.stderr
        sub=[]
        for i,(name,x,y) in enumerate(items):
            stl=FILES/(name+'.stl')
            assert sha(stl)==RECORD[name]['sha256']
            file=path/(str(i)+'.3mf')
            run('--center',str(x)+','+str(y),'--export-3mf','-o',file,stl)
            sub.append(file)
        bed=path/(stem+'.3mf')
        run('--dont-arrange','--merge','--export-3mf','-o',bed,*sub)
        parts,edge,space=analyze(bed,items,run('--info',bed),brim)
        code=path/'test.gcode'
        cfg=args.copy();cfg[cfg.index('6')]='4'
        cfg[cfg.index('35%')]=str(fill)+'%'
        cfg+=['--brim-width',str(brim)]
        if support:cfg+=guard_support
        messages=run('--dont-arrange',*cfg,'--export-gcode','-o',code,bed)
        assert not re.search(r'error|warning|floating',messages,re.I),messages[-200:]
        g=code.read_text()
        mass=float(re.search(r'filament used \[g\] = ([0-9.]+)',g)[1])
        assert abs(mass/grams-1)<.06,(mass,grams)
        duration=sum(int(n)*{'h':3600,'m':60,'s':1}[u]for n,u in re.findall(r'(\d+)([hms])',re.search(r'estimated printing time \(normal mode\) = (.*)',g)[1]))
        assert 0<duration<60000
        assert (';TYPE:Support material' in g)==support
        stats=check_gcode(g)
        assert abs(stats['toolpath_max'][2]-max(heights))<=.2
        bead=stats['toolpath_min'][:2]+stats['toolpath_max'][:2]
        bounds=[min(v['lo'][i]for v in parts)-brim for i in [0,1]]+[max(v['hi'][i]for v in parts)+brim for i in [0,1]]
        # A brim follows the first layer, which may be narrower than the
        # widest section. All edges must cover the part and stay inside its
        # envelope expanded by the brim (or optional build-plate supports).
        inward=[(a-b)*s for a,b,s in zip(bead,bounds,(1,1,-1,-1))]
        assert min(inward)>-(5 if support else 1.5) and max(inward)<brim+1.5,(stem,bead,bounds)
        out=OUT/bed.name
        out.write_bytes(bed.read_bytes())
        row=dict(file=out.name,runs=count,parts_per_run=len(items),color=color,fill_pct=fill,brim_mm=brim,
            support='snug, bed only' if support else 'off',bed_edge_mm=edge,between_parts_mm=space,
            g_per_run=mass,minutes_per_run=round(duration/60,1),height_mm=max(heights))
        print(stem,len(parts),count,mass,duration,flush=True)
        return dict(row=row,sha256=sha(out),source_digests={n:RECORD[n]['sha256']for n,x,y in items},
            preview_only=cfg,objects=parts,seconds=duration,**stats)
def run():
    OUT.mkdir(exist_ok=True,parents=True)
    assert Counter(n for _,_,q,items in JOBS for _ in range(q)for n,x,y in items)==quantities
    with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:checks=list(pool.map(make,JOBS))
    stats=dict(note='Model-only 3MF layouts. No printer profile. Centres in mm, nominal footprint 220 mm square.',
               total_parts=sum(quantities.values()),runs=sum(r['row']['runs']for r in checks),
               hours=sum(r['seconds']*r['row']['runs']for r in checks)/3600,
               grams={c:round(sum(r['row']['g_per_run']*r['row']['runs']for r in checks if r['row']['color']==c),2)for c in ('natural','green')})
    print(stats)
    stats['beds']=checks
    (CHECK/'print-beds.json').write_text(json.dumps(stats,indent=2,allow_nan=False)+'\n')
    with (OUT/'queue.csv').open('w',newline='')as f:
        writer=csv.DictWriter(f,fieldnames=list(checks[0]['row']));writer.writeheader()
        writer.writerows(x['row']for x in checks)
if __name__=='__main__':run()
