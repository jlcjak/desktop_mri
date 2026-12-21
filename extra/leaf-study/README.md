# How much of the leaf survives?

[Five-second rotating comparison](leaf-comparison.mp4) · [First frame](leaf-comparison.png)

All four volumes are synthetic. The same leaf is about 20 mm long and 13 mm across, with invented water content and relaxation values. The simulation makes its midrib and branches especially bright. No physical scanner or leaf has been measured.

| View | Angles × across × along | Field of view across / along | Minimum time |
|---|---|---|---|
| [Film](../engineering/results/ideal-volume.npz) | 44 × 27 × 29 | 24 / 24 mm | Idealized reference |
| [Standard](../engineering/results/virtual/volume.npz) | 10 × 7 × 7 | 24 / 24 mm | 73.5 min |
| [Overnight](night.npz) | 16 × 13 × 15 | 20 / 24 mm | 7 h 48 min |
| [Dense](densehi.npz) | 44 × 27 × 29 | 24 / 24 mm | 86 h 7 min 48 s |

Times assume six phase pairs per point at 0.75 seconds per shot. There is no allowance for calibration, transfers, indexing or retries. The two longer acquisitions are offline experiments. The model assumes a stationary sample, a temperature-stable field and receiver, fixed relaxation times, accurate tuning and one representative imperfect magnet set. It omits sample drying, multi-hour drift, interference and any deterioration in mechanical alignment. Physical operation over these times has not been validated.

The [echo simulator](../engineering/echo.py) uses the [plant model](../engineering/specimen.py), approximate coil and magnet fields, finite pulses, open-loop motion estimates and thermal noise. For the new NPZ files, load the JSON string in `meta` with NumPy. The `pack` and `sampled` complex arrays are the simulated signals before and after receiver noise. The film used linear gradients, zero noise and a display sharpening pass. The other three use the [host reconstruction](../console/imaging.py) with taper fractions 0.73, 0.73 and 0.57. The last two include Gaussian smoothing with 0.55 mm standard deviation. Brightness is scaled for visibility in each case. All volumes use the same camera and [ray casting](../studio/volume.cpp). Interpolation to 121 display samples per axis adds no information.

I varied only the thermal noise on the two longer exposures, with 120 noise draws per setting, seed 442220. For each draw I compared mean real signal near the center of the middle plane (within 0.6 mm of the axis) to the mean of both side bands 3–4 mm from the axis, over the middle 4 mm of length. The center was brighter in every draw for both settings. A thick object can produce that result without distinct veins. The brightest point moved between draws. Within the central 9.1 × 5.95 mm search region, the 90th percentile distance from its position without added noise was 2.0 mm for the overnight setting and 2.8 mm for the dense setting. These distances describe peak instability, not resolution. The small branching structures changed appearance across noise draws.

The [six-hour](face6h.npz) and [14-hour](face14h.npz) tests integrate through thickness with the leaf turned 90 degrees about its length. They show a brighter center in a single projection. They provide no independent depth information. The figures are acquisition-time estimates for simulations only.
