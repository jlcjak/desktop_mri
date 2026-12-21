"""What if wing flex and print error both act in the unfavourable direction?

Reuse the same synthetic prints as fit.py. Offset the two journal centres by
the full calculated flex in addition to the assembly mismatch distribution.
This deliberately counts both errors together. It is not a failure rate.
No allowance for local burrs, wear, thermal cycling, humidity or time creep.
"""
from pathlib import Path
import numpy as np
import hashlib,json
from paired_frame import paired
from fit import stack
here=Path(__file__).resolve().parent
out=here/'results'
def solve():
    m=json.loads((out/'grade.json').read_text())
    reference=json.loads((out/'fit.json').read_text())
    fm=json.loads((out/'paired-frame.json').read_text())
    A=np.array(fm['1.9']['compliance'])
    for t in fm['1.9']['tests']:
        model=paired(A,t['state'],t['pull_N'],t['soft'])
        assert abs(model['mismatch_radial_mm']-t['mismatch_radial_mm'])<1.e-8
    for cal,name in [(True,'calibrated'),(False,'raw')]:
        assert reference[name]==stack(calibrated=cal)
    study=[]
    for d in [m['reference'],m['graded'][4],m['graded'][-1]]:
        force=d['highest_interface_N']
        for label,mis in [('restrained',paired(A,separation_N=force)['mismatch_radial_mm']),
                ('compliant with additional external load',d['max_bearing_mismatch_mm'])]:
            s=stack(calibrated=True,added_mismatch_mm=mis,cube_width_mm=d['edge_mm'])
            study.append(dict(edge_mm=d['edge_mm'],br_T=d['br_T'],force_N=force,condition=label,additional_mismatch_mm=mis,
                journal=s['journal_effective_radius'],pocket=s['magnet_min_total'],all_screened=s['all_screened']))
            print(d['edge_mm'],d['br_T'],label,mis,s['journal_effective_radius']['fail'],s['magnet_min_total']['fail'],s['all_screened'])
    files=[here/'fit.py',here/'loaded_fit.py',here/'paired_frame.py',out/'fit.json',out/'grade.json',out/'paired-frame.json']
    report=dict(method=__doc__,hashes={str(p.relative_to(here.parents[1])):hashlib.sha256(p.read_bytes()).hexdigest()for p in files},cases=study)
    (out/'loaded-fit.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':solve()
