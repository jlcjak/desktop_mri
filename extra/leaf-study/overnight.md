# Can the same scan time give a cleaner shape?

[Watch the comparison](overnight.mp4) · [Earlier simulation](README.md) · [Original film assumptions](../film/README.md)

The older film assigned high vein contrast and left out receiver and field imperfections. The more recent ideal film used noiseless data and linear gradients. Neither shows a measurement of a smaller scanner. There is no matched experiment establishing whether the original hardware was better.

The three panels use the same synthetic leaf, 16 angles, 13 transverse and 15 axial encodings, six phase pairs per point, and a 0.75 s repetition interval. Minimum acquisition time is 7 h 48 min. Each display is scaled to its own peak. The second panel uses exactly the first panel's data. The third is a separate simulation with a different RF winding, pulse calibration and tuning, using the same random noise draws. No hardware files or operating presets changed.

| Simulated method | Mean normalized error | Relative reduction from original |
|---|---:|---:|
| Original with 0.55 mm smoothing | 0.3973 | — |
| Original with 0.85 mm smoothing, for comparison | 0.3785 | 4.7% |
| Nonnegative reconstruction, 16 turns | 0.3420 | 13.9% |
| Nonnegative reconstruction, experimental 18 turns | 0.3201 | 19.4% |

[Reconstruction](refine.py) uses 48 accelerated projected gradient steps, with a penalty on neighboring differences and a small penalty on total intensity. It uses no leaf template. We selected regularization on five preliminary noise draws of this same synthetic object. [Scoring](evaluate.py) used 120 further paired [noise draws](noise-tests.csv). Each score is the relative Euclidean error after clipping negative values and fitting one global amplitude to the 0.55 mm Gaussian-smoothed simulated density. This rewards matching the bulk shape and can miss the loss of small features. In this example the refined tip looks blunter. Branch-like marks can come from noise. Neither the 25 × 25 × 29 computational grid nor the display interpolation measures resolving power. No generalization to real leaves has been established.

[Coil estimates](coil-screen.csv) and [forward simulation](turns.py) use the existing circuit approximation. At 1.5365 MHz, reducing winding centerline diameter from 30.8 to 28 mm reduced estimated center signal-to-noise from 6.81 to 6.41 per mL over 50 microseconds. The smaller winding also cannot fit the existing 30 mm former. This comparison assumes unchanged pitch, turns, electronics and stray capacitance, with the modeled capacitor bank retuned. It does not simulate the earlier scanner.

At the original diameter and 24 mm turn-center span, 18 turns increased median central encoding signal-to-noise from 8.20 to 10.23 for the modeled magnet set. This is the zero spatial frequency signal, not the signal of a voxel or a vein. More turns change inductance, tuning margin, coupling and pulse behavior. The screening calculation scales wire resistance with length and omits extra proximity losses and changes in stray capacitance. Actual tuning, recovery, noise, stress and fit need testing. Retain the 16-turn reference for now.

To reproduce the numeric study offline with the project engineering dependencies, run turns.py, refine.py and evaluate.py in that order. The first script checks the 16-turn simulation against night.npz before writing test18.npz. No USB device is accessed.
