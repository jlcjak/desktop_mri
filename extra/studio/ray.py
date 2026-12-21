"""Render one turn of the illustrative reconstruction for a 30 fps film."""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
import os,subprocess
here=Path(__file__).parent
cache=Path.home()/'.cache/leaf-motion'
dest=cache/'volume-frames'
dest.mkdir(exist_ok=True,parents=True)
raw=np.load(here.parent/'engineering/results/ideal-volume.npz')
q=raw['volume']
assert q.shape==(121,121,121)
# Mild 3-D unsharp mask for display only. The saved complex array is untouched.
a=(q+.91*(q-gaussian_filter(q,3.8)))/1.135
fn=cache/'display.bin'
np.ascontiguousarray(a,np.float32).tofile(fn)
binary=cache/'volume'
subprocess.run(['g++','-std=c++17','-Wall','-O3','-march=native','-ffast-math','-fopenmp',here/'volume.cpp','-lpng','-o',binary],check=True)
subprocess.run([binary,fn,dest,'1080','772','0','150','150','17','-16','7','1'],
               check=True,env={**os.environ,'OMP_NUM_THREADS':'8'})

