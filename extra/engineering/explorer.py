"""Generate a dependency-free comparison from the saved virtual experiments.
Raw complex values remain in results/virtual. This exports positive/negative
data without synthetic detail or denoising. Browser rendering is discrete.
"""
from pathlib import Path
import numpy as np
import csv, json, sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'console'))
from imaging import Grid,reconstruct
from presets import PRESETS
data=here/'results'
def record(name,d,noise):
    s=np.load(data/'virtual'/(name+'.npz'),allow_pickle=False)
    m=d['cases'][name]['median_pack']
    g=Grid(**m['g'])
    assert g==PRESETS[name].grid
    # Scale the abstract linear object separately, and share a single window
    # for every mV-valued stage, noise level and axial position.
    images=[]
    for k in ['linear','nominal','pack','sampled']:
        img=reconstruct(s[k],g,m['tau'],window=float(s['window']))
        assert np.allclose(img,s['recon_'+k])
        images.append(img)
    for mult in [2.,4.]:
        k=s['pack']+mult*(s['sampled']-s['pack'])
        images.append(reconstruct(k,g,m['tau'],window=float(s['window'])))
    scale=[abs(images[0]).max(),max(abs(img).max()for img in images[1:3])]
    def format_map(a,f):
        q=a/f
        return np.round(np.stack((q.real,q.imag),axis=-1).reshape(-1,2),6).tolist()
    ref=s['pack'][:,g.axial//2,g.radial//2]
    single=m['sigma_mV_one_axis']
    return dict(obj=m['name'],na=g.angles,nz=g.axial,n=g.radial,span=g.fov,zspan=g.fovz,
       shot=2*m['pairs']*int(np.prod(g.shape)),tr=m['tr'],pair=m['pairs'],minute=round(m['min_minutes'],2),
       reference=np.round(abs(ref)/single,3).tolist(),
       snr=round(m['central_SNR_median'],3),levels=[float(v)for v in scale],
       maps=[format_map(a,scale[int(i>0)]) for i,a in enumerate(images)],
       risk=[int(row['n_with_any_reference_under_four_sigma']) for row in noise if row['name']==name],
       trials=int(noise[0]['trials']),experiment=m)
def build():
    meta=json.loads((data/'echo-study.json').read_text())
    with (data/'receiver-noise.csv').open()as f:noise=list(csv.DictReader(f))
    group={name:record(name,meta,noise) for name in PRESETS}
    assert all(len(value['risk'])==3 for value in group.values())
    tmpl=(here/'explorer.html').read_text()
    raw=json.dumps(group,separators=(',',':'),allow_nan=False)
    dest=here.parent/'scan-lab.html'
    dest.write_text(tmpl.replace('/*DATA*/{}',raw))
    print(dest,len(group),dest.stat().st_size)
if __name__=='__main__':build()

