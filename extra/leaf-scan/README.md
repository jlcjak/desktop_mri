# How much of the leaf survives?

**The most promising demo is a bright central rib in a thick leaf section.** Fine branches are much less reliable in the model. There is no physical scan.

[Rotating comparison, 8 s](leaf.mp4) · [First frame](leaf.png) · [Small section](section.png) · [Full leaf projection](whole.png) · [Numerical results](scores.json)

![The original film beside a calculated 36 mT reconstruction](leaf.png)

The left side uses the [original ideal volume](../engineering/results/ideal-volume.npz) with the film's display sharpening. The right side uses a new simulation of the same approximately 20 × 13 mm [synthetic succulent](../engineering/specimen.py) in a 17 × 17 × 24 mm field. Both turn at the same scale and angle. The right volume uses the unaltered signed Fourier reconstruction followed by 0.45 mm standard-deviation Gaussian smoothing for display. It is scaled to its own peak. The original film's volume renderer uses a nonlinear brightness threshold, so shapes and holes can appear that are absent from the model. No outline or known vein paths enter the image.

## Which experiment makes sense?

The existing `plant` mode takes a stationary, face-on projection through a central **8 × 8 mm section** in about 100 minutes. The section preserves full thickness. A projection sums signal through that thickness. It cannot establish the depth of a vessel. A specimen that shows little difference between the rib and surrounding tissue may give only a bright patch.

![Three variants of the same thick section](section.png)

The standard fine 3D field is only 10.4 × 10.4 × 14.4 mm. Shrinking the model to 60% in all directions leaves just 21.6% of the original volume. The central line failed to reproduce in the split test with the 15 h 50 min preset at that scale. The full-size results below use wider, **offline experimental schedules**. They have not been added to the instrument. The time estimates include five seconds per view with no allowance for setup, delays or repeats.

| Simulated experiment | Time | Central line, complete data and both halves | All four side branches, complete data and both halves |
|---|---:|---:|---:|
| 8 mm square, existing `plant` projection | 1 h 40 min | 250/256 | 0/256 |
| Same section, quarter assigned tissue differences | 1 h 40 min | 0/256 | 0/256 |
| Same section, no extra vein contrast | 1 h 40 min | 0/256 | 0/256 |
| Same section, existing `deep` 3D | 15 h 50 min | 30/256 | 0/256 |
| 60% scale whole leaf, existing `deep` 3D | 15 h 50 min | 0/256 | 0/256 |
| Original size, wider projection | 1 h 37 min | 253/256 | 0/256 |
| Original size, wider projection | 15 h 30 min | 256/256 | 4/256 |
| Original size, wider 3D from the movie | 15 h 38 min | 204/256 | 0/256 |

![Face-on projections at the original scale](whole.png)

The longer face-on projection picked up all four side branches in 212 of 256 complete scans when the film's strong contrast was assumed. Only four trials reproduced all four in both halves. Reducing the assigned differences to one quarter gave zero complete scans with all four branches. Doubling read noise in the 100-minute section test lowered the central line result from 250 to 12 of 256. These are counts of noise trials on one modeled assembly, not success probabilities for real leaves.

## How to read the test

- [Simulate](simulate.py) integrates the original leaf between its two surfaces with a 0.20 mm lateral grid and 20 Gauss points through the thickness. The full leaf uses 83,900 integration sites. Five checks using a finer grid and 32 points through thickness gave peak signed differences under 0.02 times the modeled noise standard deviation on the evaluated display grids.
- The [multi-echo model](../millimeter/VALIDATION.md) includes coil and magnet fields, receiver noise and imperfect positioning. The assigned densities and relaxation times were invented for the original leaf study. The reduced contrast case moves the vascular density, T1 and T2 differences a quarter of the way from background to the original values. It keeps the shape and background layers intact. A separate control retains only the extra midrib contrast.
- [Scoring](score.py) uses the known central 4 mm of the rib and short segments of the two innermost branch pairs. Each signed average and its difference from **each** neighbouring flank must reach three estimated noise standard deviations. The flanks are 1.5 mm to either side of the main rib and about 0.96 mm either side of a branch at original scale. For a volume, measurements follow the hypothetical feature depth. For a projection, the transverse and axial coordinates suffice. These are tests at known locations. They do not measure blind identification or prove anatomy.
- Each of 256 draws regenerates complex read noise, fits an independent reference phase for each view and repeats the test on both halves and their weighted combination. Both halves share the same simulated mean and systematic errors. The test approximates noise from the linear weights with fixed phase and includes spatial covariance. Score seed 911730 is separate from the display seed 626. Scores use signed data before display smoothing or clipping.
- A [published study on rapeseed leaves](https://link.springer.com/article/10.1186/s13007-024-01187-2) used 1.5 T and a dedicated receiver setup. It illustrates how a thin vein's signal can average with nearby tissue. It supplies no calibration for this 36 mT demonstrator or a succulent.
- The nominal maximum radius of the sampled full leaf is about 6.7 mm in a 7.9 mm radius holder, before supports and containment. Real fit, sealing, specimen stability, drift over hours, RF recovery and actual tissue contrast are unverified. Only a physical comparison against a registered optical view, a shifted specimen, a repeat and an empty support can establish what is being seen. The [bench requirements](../millimeter/BENCH.md) and [order hold](../../.backplane/review.md) still apply. Never run the prototype unattended.

## Reproduce offline

These files sit beside the saved studies and leave both archives, firmware and board designs unchanged. Start in `extra/leaf-scan` with the [engineering requirements](../millimeter/validation/requirements.txt), a C++17 compiler with OpenMP and libpng, FFmpeg and Noto Sans. The simulation and movie support CPU or CUDA. The checked build used Python 3.13 and CuPy 14.3.0. Omit `--cuda` for CPU, which can take much longer. Use a disposable project copy to regenerate outputs.

```sh
python simulate.py --cuda
python simulate.py --cuda --fine face face-null small full section
python score.py
python projection.py
python compare.py --cuda
```

The NPZ files hold the complex simulated means, the specific noisy k-space example, and JSON metadata. The [movie generator](compare.py) uses a GPU adaptation of the [original C++ ray caster](../studio/volume.cpp) or the original CPU code. On CUDA systems, `python compare.py --check` compares a rendered frame with the CPU reference. The saved video has 240 H.264 frames at 30 fps. No command in this study operates the scanner.
