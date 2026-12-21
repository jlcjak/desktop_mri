"""Static location of the actual SolidCraft and KiCad meshes. Blender units are metres."""
import bpy,math,os,sys,json,csv
from pathlib import Path
from mathutils import Vector, Matrix, Euler,Quaternion
from collections import defaultdict
root=Path(project)
studio=root/"extra/studio"
engineering=root/"extra/engineering/results"
out=root/"extra/media"
cache=Path.home()/".cache/leaf-motion"
out.mkdir(exist_ok=True,parents=True)
cache.mkdir(exist_ok=True,parents=True)
scr=bpy.context.scene
source=defaultdict(list)
def read_assets():
    if not any(o.get('source') for o in bpy.data.objects):
        with bpy.data.libraries.load(str(studio/'hardware.blend'), link=False) as (available,load):
            load.objects=available.objects
    source.clear()
    for o in bpy.data.objects:
        if o.get('source'):source[o['part']].append(o)
    assert sum(map(len,source.values()))==201
read_assets()
placements=json.loads((root/'extra/design/placements.json').read_text())
cables=json.loads((engineering/'paths.json').read_text())
byRef={r["ref"]:r for r in placements}
def matrix(m):
    return Matrix([m[i:i+3]+[m[i+3]*.001] for i in [0,4,8]]+[[0,0,0,1]])
def mm(v):return Vector(v)*.001
def xyz(p):return mm([p[2],p[0],p[1]])
def mm3(p):return [round(float(s)*1000,4)for s in p]
