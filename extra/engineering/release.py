#!/usr/bin/env python3
"""Offline verification and packaging. Does not connect to hardware or vendors.

By default, validate the fixed set of release inputs under the project root.
Use --pack to create the private prototype ZIP in extra/. Only a cleanly
verified archive is moved to the output path. Never uploads anything.
"""
import argparse, csv, hashlib, json, os, re, tempfile, zipfile
from pathlib import Path
from decimal import Decimal
from collections import Counter

ROOT=Path(__file__).resolve().parents[2]
E=ROOT/'extra'
D=E/'engineering'
S=D/'results'
M=ROOT/'mfg'
OUT=E/'desktop-mri-prototype.zip'
SKIP={'desktop','detail','motorized','motorized_probe','probe','scanner'}
def require(ok,desc):
    if not ok: raise ValueError(desc)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def js(p):return json.loads(p.read_text(encoding='utf-8'))
def readcsv(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def records(filename):return js(S/(filename+'.json'))
def digestmap(ref,places):
    for k,h in ref.items():
        p=next((base/k for base in places if (base/k).is_file()),None)
        require(p and sha(p)==h,'Check source '+k)
def check_list(file,folder):
    for line in file.read_text().splitlines():
        h,path=line.split('  ',1)
        require(sha(folder/path)==h,'Source digest changed '+path)
def inputs():
    files={ROOT/'README.md',ROOT/'START-HERE.html',ROOT/'.backplane'/'review.md',ROOT/'.backplane'/'intent.md',E/'assembly-viewer.html',E/'scan-lab.html'}
    for k in ('console','gradient'):
        b=ROOT/'boards'/k
        for p in b.rglob('*'):
            if not p.is_file()or any(w.startswith(('.','~','_autosave'))or w.endswith('-backups')for w in p.relative_to(b).parts):continue
            if p.name in ('sym-lib-table','fp-lib-table','plan.json','expected.txt')or p.suffix in ('.kicad_pro','.kicad_sch','.kicad_pcb','.kicad_mod','.kicad_dru','.kicad_sym','.lib')or p.name.endswith(('.fab.json','.source.json')):
                files.add(p)
    for p in (ROOT/'mech').glob('*'):
        if p.suffix in ('.sc','.step')and p.stem not in SKIP and not p.name.startswith(('.','~')):files.add(p)
    for folder in [M,*[E/n for n in ('console','firmware','build','engineering','sourcing','media','design','print','studio')]]:
        for p in folder.rglob('*'):
            if not p.is_file()or p.is_symlink():continue
            if p.name.startswith(('.','~'))or p.suffix in ('.pyc','.bak','.lck','.lock','.blend1','.tmp','.log','.so','.o','.elf'):continue
            if any(k.startswith('.')or k in ('__pycache__','node_modules','target')for k in p.relative_to(folder).parts):continue
            if p.is_relative_to(E/'firmware'/'build'):continue
            if p.is_relative_to(E/'console') and p.suffix not in ('.py','.txt','.md','.uf2','.csv'):continue
            if p.is_relative_to(E/'console') and p.name.endswith('.csv')and p.name not in ('cubes.csv','ties.csv'):continue
            if p.is_relative_to(E/'console') and p.parent!=E/'console':continue
            files.add(p)
    for p in files:require(p.is_file()and not p.is_symlink()and p.stat().st_size>0,str(p))
    return sorted(files)

def validate_boards():
    src=records('readback')
    quantities=Counter()
    five=Counter()
    mpn={}
    for k,n,size in [('console',152,[150,90]),('gradient',1,[62,130])]:
        folder=M/k
        data=src['boards'][k]
        fab=js(ROOT/'boards'/k/(k+'.fab.json'))
        opt=fab['options']
        require(fab['qty']==5 and [opt[b] for b in ('layers','thickness_mm','copper_oz')]==[2,1.6,1],k+' fabrication')
        require([fab['features'][d+'_mm'] for d in ['width','height']]==size,k+' envelope')
        check_list(folder/'verification/source-sha256.txt',ROOT)
        check_list(folder/'SHA256SUMS',folder)
        copper=js(folder/'verification/copper-audit.json')
        require(copper['verdict']=='certified' and copper['audited']and copper['exact'] and not any(copper[s]for s in ('opens','shorts','undecided','missing_pads')),k+' copper')
        require(sha(folder/copper['checked_file'])==copper['sha256']and sha(ROOT/copper['netlist'])==copper['netlist_sha256'],k+' audit digests')
        with zipfile.ZipFile(folder/copper['checked_file']) as z:
            source={p.name:p.read_bytes() for p in (folder/'gerbers').iterdir()if p.is_file()}
            require(source=={j:z.read(j)for j in z.namelist()},k+' drill and Gerber zip')
        for f in ('glb','step'):
            q=js(folder/('verification/'+f+'-models.json'))
            require(not q['missing_required_refs'] and q['summary']['included']==n,k+' models '+f)
        bom=readcsv(folder/(k+'-BOM.csv'))
        cpl=readcsv(folder/(k+'-CPL.csv'))
        covered=set()
        for row in bom:
            code=row['LCSC Part #']
            refs=row['Designator'].split(',')
            require(row['MPN']and row['MPN']==mpn.setdefault(code,row['MPN']),code+' MPN')
            require(len(refs)==int(row['Quantity']),code+' count')
            for ref in refs:
                require(ref not in covered and data['records'][ref][2:4]==[row['MPN'],code],k+' BOM '+ref)
                covered.add(ref)
                quantities[code]+=(1 if k=='console' else 2)
                five[code]+=5
        require(n==len(covered)==data['placements']==len(cpl)and covered=={v['Designator']for v in cpl}and all(v['Layer']=='T' for v in cpl),k+' coverage')
        audit=records('placement-audit')[k]
        require(audit['components']==n and audit['unique_features']==(470 if k=='console'else 4),k+' placement proof')
        digestmap(audit['inputs'],[ROOT/'boards'/k,folder,D/'data'])
        print(k,n,'placements. Saved BoM, position file, source, 3D coverage and plotted copper match.')
    stock=readcsv(M/'parts-stock.csv')
    require(len(stock)==len(mpn)==54 and sum(quantities.values())==154 and sum(five.values())==765,'installed quantities')
    for row in stock:
        code=row['Part code']
        require(mpn[code]==row['MPN']and row['Assembly']=='economic'and int(row['Stock at check'])>=five[code],code+' stock snapshot')
        require(int(row['Qty in instrument'])==quantities[code]and int(row['Qty for five of each board'])==five[code],code+' stock count')
    require({v['Part code']for v in stock}==mpn.keys(),'stock coverage')
    print('54 order codes. Quantities in one scanner and five boards of each type match the archived inventory snapshot.')
def validate_build(files):
    quantity=Counter()
    layouts=records('print-beds')
    slices=records('slices')
    require(len(slices)==18 and len(layouts['beds'])==14,'print set')
    for n,r in slices.items():
        p=M/'print'/(n+'.stl')
        require(sha(p)==r['sha256']and r['mesh']['manifold']=='yes' and not r['warnings'],n+' print audit')
    for j in layouts['beds']:
        row=j['row']
        p=E/'print'/row['file']
        require(sha(p)==j['sha256']and len(j['objects'])==row['parts_per_run'],row['file'])
        for obj in j['objects']:
            n=obj['name']
            require(j['source_digests'][n]==slices[n]['sha256'],row['file']+' source '+n)
            quantity[n]+=row['runs']
    require(quantity==Counter({r['part']:int(r['quantity'])for r in readcsv(S/'slices.csv')}),'printed counts')
    require(quantity.total()==41 and sum(r['row']['runs'] for r in layouts['beds'])==20,'job totals')
    require(len(readcsv(E/'print/queue.csv'))==14,'print queue')
    stages=js(E/'design/placements.json')
    installed=Counter(item['file'] for item in stages)
    require(len(stages)==len(set(s['ref']for s in stages))==147,'scene count')
    require(installed['core_cube']==64 and installed['gradient']==2 and installed['console']==1 and installed['stepper']==1,'assembly parts')
    for aid in ['fit_tile','fit_plug','loading_mask']:require(quantity.pop(aid)==1,aid)
    require(quantity.total()==38 and all(installed[k]==quantity[k]for k in quantity),'installed count')
    for n in (set(installed)-{'console','gradient'})|set(slices)|{'motorized_open','stack'}:
        for ext in ('.step','.sc'):require(ROOT/'mech'/(n+ext)in files,n+ext)
    audit=records('interference')
    require(audit['checked']==353 and not audit['unchecked']and audit['count']==6 and
        all({r['a_part']['component'],r['b_part']['component']}=={'wood screw','base'}for r in audit['interferences']),'STEP fit record')
    digestmap(js(E/'studio/hardware-inputs.json'),[ROOT])
    require(sha(E/'assembly-viewer.html')==records('viewer')['viewer_sha256'],'offline viewer')
    print('18 printable meshes, 14 layouts, 20 jobs, 38 installed pieces and three aids. Assembly and studio sources present.')
def validate_reports():
    count=0
    for p in S.glob('*.json'):
        q=js(p)
        if not isinstance(q,dict):continue
        for key in ('sha256','input_sha256','hashes','source_hashes'):
            h=q.get(key)
            if isinstance(h,dict):
                digestmap(h,[ROOT,E,D,S,E/'design',E/'studio'])
                count+=len(h)
    require(records('loopback')['total_frames']==14104 and records('axis-check')['frames']==7840,'software frame tests')
    films=records('frame-audit')['cases']
    require(len(films)==3 and films['indexer']['camera_static'] and
            all(v['checked_frames']==450 and v['placements']==147 and v['max_fixed_error']<1e-5
                and max(v['max_moving_error'].values())<1e-5 for v in films.values()),'saved animation frames')
    require(records('firmware')['bytes']==(E/'console/leaf.uf2').stat().st_size==83968,'UF2')
    require(len(list((S/'virtual').glob('*.npz')))==10,'offline data')
    for k in ('desktop-mri','inside','loading'):require((E/'media'/(k+'.mp4')).stat().st_size>1000000,k)
    for k in ('build-guide','base-template','echo-test','field-check','order-notes','placement-guide','pole-template','print-queue','retention'):
        p=E/'build'/(k+'.pdf')
        require(p.read_bytes().startswith(b'%PDF'),k)
    rows=readcsv(E/'sourcing/retail.csv')
    require(len(rows)==len(set(r['ASIN']for r in rows))==21 and sum(int(r['Packs in guest basket'])for r in rows)==31,'guest basket')
    require(sum(Decimal(r['EUR total'])for r in rows)==Decimal('361.60'),'basket snapshot')
    print(count,'evidence input digests matched. Firmware, synthetic scans, films, worksheets and guest basket snapshot present.')

def validate_links(files):
    n=0
    for path in re.findall(r'(?:href|src|poster|data-path)="([^"]+)"',(ROOT/'START-HERE.html').read_text(encoding='utf-8')):
        if not path.startswith('#'):require(ROOT/path in files,'Missing start-page asset '+path)
    for f in files:
        if f.suffix!='.md':continue
        for v in re.findall(r'\]\(([^)]+)\)',f.read_text(encoding='utf-8')):
            if v.startswith(('https://','http://','#')):continue
            p=(f.parent/v.split('#')[0]).resolve()
            require(p in files or (p.is_dir()and any(k.is_relative_to(p)for k in files)),f.name+' missing link '+v)
            n+=1
    print(n,'local Markdown links checked.')

def package(files):
    # Stable paths, permissions and timestamps keep repeated archives comparable.
    prefix='desktop-mri/'
    manifest={p.relative_to(ROOT).as_posix():sha(p)for p in files}
    sums=''.join(h+'  '+n+'\n'for n,h in manifest.items()).encode()
    with tempfile.TemporaryDirectory(dir=E)as t:
        temp=Path(t)/OUT.name
        with zipfile.ZipFile(temp,'w')as z:
            def add(name,data):
                info=zipfile.ZipInfo(prefix+name,(2026,12,21,0,0,0))
                info.create_system=3
                info.external_attr=(0o100755 if name.endswith('.sh')else 0o100644)<<16
                kind=zipfile.ZIP_STORED if name.endswith(('.mp4','.3mf','.npz','.zip','.png','.gz'))else zipfile.ZIP_DEFLATED
                z.writestr(info,data,compress_type=kind,compresslevel=6)
            add('SHA256SUMS',sums)
            for k in manifest:add(k,(ROOT/k).read_bytes())
        with zipfile.ZipFile(temp)as z:
            require(len(z.namelist())==1+len(files)and z.read(prefix+'SHA256SUMS')==sums,'manifest')
            for n,h in manifest.items():
                with z.open(prefix+n)as f:
                    require(hashlib.file_digest(f,'sha256').hexdigest()==h,n+' archive digest')
        require(all(sha(ROOT/k)==v for k,v in manifest.items()),'Source changed during packaging')
        os.replace(temp,OUT)
    receipt=sha(OUT)+'  '+OUT.name+'\n'
    OUT.with_suffix('.sha256').write_text(receipt)
    print(OUT.name,len(files),'verified contents plus manifest',OUT.stat().st_size,'bytes')
    print(receipt,end='')
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack',action='store_true',help='write or replace the local prototype package')
    args=parser.parse_args()
    files=inputs()
    validate_boards()
    validate_build(files)
    validate_reports()
    validate_links(files)
    print('Content and checksum check only. Order on hold. Bench data outstanding.')
    if args.pack:package(files)
if __name__=='__main__':main()
