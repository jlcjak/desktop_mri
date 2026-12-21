"""Print stills from the self-contained WebGL assembly model. Requires Playwright and Chromium."""
import os,base64,json
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
out=ROOT/'extra/build/art'
out.mkdir(parents=True,exist_ok=True)
setupjs="""
()=>{
 camera.style.position='fixed';camera.style.left='0';camera.style.top='0';
 camera.style.background='transparent';camera.style.maxWidth='none';camera.style.maxHeight='none';
 window.ordinary=show;window.offsets=translation;
 window.pic=(o)=>{
   let [modeN,az,el,time,w,h,cutN,leads,magnify,scope,offset,special]=o;
   mode=modeN; angle=radians(az);pitch=radians(el);timer=time;cut=cutN;wire=leads;zoom=magnify;
   let scopeSet=new Set(scope||[]);
   show=n=>scopeSet.size?scopeSet.has(n.ref)||scopeSet.has(':'+n.group):window.ordinary(n);
   translation=(s,l)=>{let a=offset[s.ref]||offset[':'+s.group]||null;
      if(a)return a;
      if(special==='assembly')return [0,0,0];
      return window.offsets(s,l)
   };
   camera.style.width=w+'px';camera.style.height=h+'px';draw();
   if(gl.getError()!=0)throw Error('draw failed');
   return [camera.toDataURL(),fit,origin,axes,+camera.dataset.visible]
 }
}
"""
figs={}
with sync_playwright() as pw:
    with pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--disable-background-networking','--no-default-browser-check','--no-first-run','--enable-unsafe-swiftshader','--use-angle=swiftshader']) as b:
        browser=b.new_page(viewport={'width':1900,'height':1000},device_scale_factor=1)
        browser.goto((ROOT/'extra/assembly-viewer.html').as_uri())
        browser.wait_for_function("document.documentElement.dataset.ready=='true'",timeout=35000)
        browser.evaluate(setupjs)
        def fig(name,m=1,az=12,el=15,t=0,w=1840,h=880,cut=0,wire=0,zoom=1.09,group=None,d=None,s=''):
            data,fit,cen,axes,n=browser.evaluate('args=>window.pic(args)',[m,az,el,t,w,h,cut,wire,zoom,group or [],d or {},s])
            assert n>0
            (out/(name+'.png')).write_bytes(base64.b64decode(data.partition(',')[2]))
            figs[name]=dict(width=w,height=h,fit=fit,centre=cen,axes=axes,n=n)
            print(name,n,round(fit,2),flush=True)
        fig('tour',0,24,16,wire=1,w=1900,h=975,zoom=1.14)
        fig('section',0,-14,8,cut=1,wire=1,w=1900,h=750)
        fig('poles',2,90,0,0,w=1180,h=1180,cut=1,zoom=1.2,group=['PAN1']+[f'M{i}'for i in range(1,17)])
        fig('stack',2,28,12,10,w=1820,h=1160)
        fig('endframe',1,70,19,w=1550,h=1280,group=['FRONT','G1','G2','FORMER','L1','TUBE','SEND','TANK'])
        fig('wind',3,6,-34,w=1590,h=820,group=['FORMER','L1'])
        fig('wires',3,35,10,w=1570,h=1130,group=['FORMER','L1','FRONT','SEND','TANK'])
        fig('coils',3,34,32,12,w=1680,h=1110)
        fig('service',1,0,0,w=1900,h=1100,group=[':stand',':spacers',':studs',':ring1',':ring2',':ring3',':ring4',':motor','DRIVE','TUBE','CAP','FORMER','L1'])
        fig('screws',1,25,18,w=1730,h=1100,group=[':stand',':spacers',':studs',':motor','DRIVE','TUBE','CAP','FORMER','L1'])
        fig('dog',1,37,11,w=1770,h=785,group=[':motor','DRIVE','TUBE'],d={':motor':[-33,0,0],'TUBE':[46,0,0]})
        fig('joint',1,45,-17,w=1490,h=870,group=['MOTOR','SHAFT','DRIVE'],d={'DRIVE':[28,0,0]})
        fig('rfend',3,90,0,w=1200,h=980,group=['FRONT','G1','G2','TUBE','CAP','SEND','TANK','G1 lead','G2 lead'])
        fig('fitplates',3,23,20,w=1820,h=910,group=[':stand','G1','G2','TUBE','FORMER','L1'],d={'G1':[105,0,0],'G2':[60,0,0]})
        fig('seating',4,-13,15,2,w=1820,h=740,cut=1)
        fig('load',4,7,18,4.05,w=1880,h=650)
        fig('circuit',5,90,90,w=1780,h=1130,cut=1,zoom=1.17)
        fig('leadout',5,112,29,w=1790,h=1100,group=[':controller','SEND','TANK','G1','G2','G1 lead','G2 lead','motor lead','L1','FORMER'])
        fig('protect',5,38,25,w=1570,h=940,wire=1,group=[':controller','SEND','TANK',':guard','FRONT','G1','G2','G1 lead','G2 lead','CAP','TUBE'])
        fig('wiring',3,105,66,w=1780,h=1130,group=[':controller','SEND','TANK','G1','G2','G1 lead','G2 lead','L1','FORMER','CAP','TUBE'])
(out/'projections.json').write_text(json.dumps(figs,indent=2)+'\n')
