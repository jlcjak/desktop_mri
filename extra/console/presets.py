"""Named experiments shared by the console and the independent signal model.
All frequencies and pulse calibrations still require a physical measurement.
"""
from __future__ import annotations
from dataclasses import dataclass,asdict
from imaging import Grid

@dataclass(frozen=True)
class Experiment:
    sample:str
    grid:Grid
    tau:int
    pairs:int
    tr:float
    span:float
    window:float=.73
    def settings(self):
        return dict(**asdict(self.grid),tau=self.tau,pairs=self.pairs,tr=self.tr,
                    span=self.span,window=self.window)
    def duration(self):
        a,b,c=self.grid.shape
        return 2*self.pairs*self.tr*a*b*c

quick=Grid(angles=12,radial=13,axial=1)
modest=Grid(angles=12,radial=9,axial=1,fov=20)
coarse=Grid(angles=10,radial=7,axial=7)
PRESETS={
    'profile':Experiment('water',Grid(angles=1,radial=7,axial=1),1250,6,1.20,160),
    'tube':Experiment('tube',Grid(angles=1,radial=9,axial=9,fov=20,fovz=40),1550,4,1.2,170),
    'quick_water':Experiment('water',quick,1900,2,.6,50),
    'quick_leaf':Experiment('leaf',quick,1900,2,.6,50),
    'disk':Experiment('water',modest,1550,4,1.2,170),
    'cross':Experiment('leaf',modest,1550,5,.75,170),
    'twin':Experiment('double',modest,1550,6,1.15,170),
    'side':Experiment('leaf',Grid(angles=1,radial=11,axial=11),1550,6,.75,170),
    'volume':Experiment('leaf',coarse,1550,6,.75,170),
    'control':Experiment('water',coarse,1550,5,1.20,170)
}
