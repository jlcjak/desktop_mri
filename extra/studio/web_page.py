"""Create the independent, offline assembly viewer from Blender display meshes."""
import json,base64,hashlib,zlib,math
from pathlib import Path
import numpy as np
S=Path(__file__).parent.resolve()
cache=Path.home()/'.cache/leaf-motion'
meta=json.loads((cache/'browser.json').read_text())
raw=(cache/'browser.bin').read_bytes()
v=zlib.decompress(raw)
assert hashlib.sha256(v).hexdigest()==meta['packet_sha256']
assert len(v)==12*(meta['n']+meta['triangles'])
p=np.frombuffer(v,dtype='<i2',count=meta['n']*6).reshape(-1,6)[:,:3].astype(float)/140.
indx=np.frombuffer(v,dtype='<u4',offset=12*meta['n'])
assert max(indx)<meta['n']
for file in (S/'hardware.blend',S.parent/'design'/'placements.json',S.parent/'engineering/results'/'movement.npz',S.parent/'engineering/results'/'paths-short.json'):
    assert hashlib.sha256(file.read_bytes()).hexdigest()==meta['inputs'][file.name]
refs={r['ref']for r in json.loads((S.parent/'design'/'placements.json').read_text())}
nodes=meta['nodes']
assert len(nodes)<255 and {t['ref']for t in nodes}>=refs
deviation=[]
for t in nodes:
    q=p[indx[t['first']:t['first']+t['n']]]
    deviation.append(max(np.max(abs(q.min(0)-t['low'])),np.max(abs(q.max(0)-t['high']))))
assert max(deviation)<.004,max(deviation)
assert len(meta['angles'])==1501 and abs(meta['angles'][-1][-1]-math.tau)<.003
html=(S/'viewer.html').read_text().replace('/*HEADER*/{}',json.dumps(meta,separators=(',',':'))).replace('__COMPRESSED__',base64.b64encode(raw).decode())
out=S.parent/'assembly-viewer.html'
out.write_text(html)
report=dict(nodes=len(nodes),installed_refs=len(refs),total_triangles=meta['triangles'],max_envelope_rounding_mm=max(deviation),frame_count=len(meta['angles']),source_hashes=meta['inputs'],viewer_sha256=hashlib.sha256(out.read_bytes()).hexdigest())
print(out,out.stat().st_size,report['max_envelope_rounding_mm'])
(S.parent/'engineering'/'results'/'viewer.json').write_text(json.dumps(report,indent=2)+'\n')
