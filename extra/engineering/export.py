"""Rebuild both board packages. Run from the repository with the matching KiCad tools.
No KiCad file is modified. A nonzero ERC/DRC exit or a missing placement aborts export.
"""
import argparse,csv,subprocess,sys,os,zipfile,hashlib,shutil,json
from pathlib import Path
from collections import defaultdict
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[2]
CLI=os.environ.get('KICAD_CLI','kicad-cli')
CONVERTER=Path(os.environ.get('POSITION_CONVERTER',str(Path.home()/'.backplane/hub/kistack/skills/export/scripts/convert_position.py')))
def run(*cmd):
    p=subprocess.run(list(map(str,cmd)),text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if p.returncode:
        print(p.stdout[-900:],p.stderr[-900:])
        p.check_returncode()
    return p.stdout
def table(file):
    with file.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(file,rows):
    with file.open('w',encoding='utf-8',newline='') as f:csv.writer(f).writerows(rows)
def digest(file):return hashlib.sha256(file.read_bytes()).hexdigest()
from placement import save_placement
def package(n,dst,models):
    out=dst/n
    spec=ROOT/'boards'/n
    board=spec/(n+'.kicad_pcb')
    sch=spec/(n+'.kicad_sch')
    out.mkdir(exist_ok=True,parents=True)
    check=out/'verification'
    check.mkdir(exist_ok=True)
    fields='--severity-error --severity-warning --exit-code-violations'.split()
    run(CLI,'sch','erc',*fields,'--format','report','-o',check/'erc.txt',sch)
    run(CLI,'pcb','drc',*fields,'--schematic-parity','--refill-zones','--format','report','-o',check/'drc.txt',board)
    run(CLI,'sch','export','pdf','--exclude-pdf-property-popups','-o',out/(n+'-schematic.pdf'),sch)
    fil=check/'components.csv'
    run(CLI,'sch','export','bom','--fields','Reference,Value,Footprint,MPN,LCSC,Manufacturer,EXCLUDE_FROM_BOM','--labels','Ref,Value,Footprint,MPN,LCSC,Manufacturer,Exclude','--exclude-dnp','-o',fil,sch)
    rows=table(fil)
    groups=defaultdict(list)
    for r in rows:
        assert all(r[k] for k in ('Ref','Value','Footprint','MPN','LCSC','Manufacturer')),r
        assert not r['Exclude'] and r['LCSC'].startswith('C'),r
        groups[(r['Value'],r['Footprint'].split(':')[-1],r['MPN'],r['LCSC'])].append(r['Ref'])
    write(out/(n+'-BOM.csv'),[['Comment','Designator','Footprint','LCSC Part #','MPN','Quantity']]+[[v,','.join(rr),fp,sku,mpn,len(rr)] for (v,fp,mpn,sku),rr in groups.items()])
    orig=check/'locations.csv'
    run(CLI,'pcb','export','pos','--format','csv','--units','mm','--side','both','--exclude-dnp','--exclude-bom','-o',orig,board)
    if CONVERTER.is_file():
        run(sys.executable,CONVERTER,orig,check/'anchors.csv')
    else:
        write(check/'anchors.csv',[['Designator','Mid X','Mid Y','Layer','Rotation']]+[[p['Ref'],p['PosX'],p['PosY'],'T' if p['Side'].lower() in ('top','front') else 'B',p['Rot']] for p in table(orig)])
    pp=table(check/'anchors.csv')
    assert all(r['Layer']=='T' for r in pp)
    assert len(rows)==len(pp)==len({r['Ref'] for r in rows})=={'gradient':1,'console':152}[n],(len(rows),len(pp))
    assert {r['Designator'] for r in pp}=={r['Ref'] for r in rows}
    save_placement(n,board,rows,pp,out)
    with TemporaryDirectory() as tmp:
        td=Path(tmp)
        run(CLI,'pcb','export','gerbers','--layers','F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,Edge.Cuts','--precision','6','--subtract-soldermask','--check-zones','--no-protel-ext','-o',tmp+os.sep,board)
        run(CLI,'pcb','export','drill','--format','excellon','--drill-origin','absolute','--excellon-units','mm','--excellon-zeros-format','decimal','--excellon-oval-format','route','--excellon-separate-th','--generate-report','--report-path',check/'drill.txt','-o',tmp+os.sep,board)
        files=sorted(list(td.glob('*.gbr'))+list(td.glob('*.drl')))
        assert len(list(td.glob('*.gbr')))==8 and list(td.glob('*.drl')),files
        view=out/'gerbers'
        view.mkdir(exist_ok=True)
        assert not ({p.name for p in view.iterdir()}-{p.name for p in files}), "unexpected artwork in gerber folder"
        with zipfile.ZipFile(out/(n+'-Gerbers.zip'),'w',compression=zipfile.ZIP_DEFLATED) as z:
            for file in files:
                data=file.read_bytes()
                if file.suffix=='.gbr':assert data.rstrip().endswith(b'M02*'),file
                if file.suffix=='.drl':assert b'M30' in data
                z.write(file,file.name)
                (view/file.name).write_bytes(data)
        with zipfile.ZipFile(out/(n+'-Gerbers.zip'),'r') as z:
            assert all((view/file.name).read_bytes()==z.read(file.name) for file in files)
    # A previous copper audit references a specific archive byte-for-byte.
    # Require a fresh check whenever the generated files are replaced.
    old=check/'copper-audit.json'
    if old.exists() and json.loads(old.read_text()).get('sha256')!=digest(out/(n+'-Gerbers.zip')):
        old.unlink()
    if models:
        for ext in ('step','glb'):
            options=['--force','--no-dnp','--subst-models','--model-report',check/(ext+'-models.json')]
            if ext=='glb':options+=['--include-pads','--include-tracks','--include-zones','--include-silkscreen','--include-soldermask']
            run(CLI,'pcb','export',ext,*options,'-o',out/(n+'.'+ext),board)
    (check/'source-sha256.txt').write_text(''.join(f'{digest(f)}  {f.relative_to(ROOT)}\n' for f in [board,sch,*spec.glob('*.kicad_pro'),*spec.glob('*.fab.json'),*spec.glob('*.kicad_dru'),*sorted(spec.glob('*.pretty/*.kicad_mod')),*sorted((spec/'sim/models').glob('*'))]))
    (out/'SHA256SUMS').write_text(''.join(f'{digest(f)}  {f.relative_to(out)}\n' for f in sorted(out.rglob('*')) if f.is_file() and f.name!='SHA256SUMS'))
    print(n,len(pp),'top placements,',len(groups),'BOM entries,',len(files),'Gerber and drill files',flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--models',action='store_true')
    a.add_argument('--output',type=Path,default=ROOT/'mfg')
    a.add_argument('boards',nargs='*',default=['gradient','console'])
    args=a.parse_args()
    for n in args.boards:
        assert n in ('console','gradient')
        package(n,args.output,args.models)



