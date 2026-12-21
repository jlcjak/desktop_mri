# Desktop MRI · 1 mm design study

**Hold the order. The new sequence works in numerical experiments and software replays. No physical scan has been taken.**

[Illustrated design, 11 pages](media/guide.pdf) · [Interactive scans](VIEW.html) · [Depth sweep](media/slices.mp4) · [Sample registration sheet](media/alignment.pdf) · [Bench protocol](BENCH.md) · [Validation and sources](VALIDATION.md)

[![Simulated test of hidden oil-filled channels with a known grid](media/hidden-pattern.png)](VIEW.html)

## What I would build first

Use the saved 36 mT frame, coil, console and two identical gradient boards. Start with the motor disconnected. The first target is a **row of three 1 mm liquid channels separated by 1 mm walls**, seen along the 8 mm liquid columns. A projection adds signal along each column. A clear row with two dark gaps is a useful, falsifiable first result.

Once it works, have somebody else load a hidden pattern in a 4 × 4 grid of these channels. Save the predicted pattern before uncovering the sample. That makes a more convincing demonstration than a known shape. Run an independently placed control with a missing channel. The [viewer](VIEW.html) includes a simulated letter, three rods displacing oil, the empty controls and an invented pepper cross-section.

A point response describes blur around a tiny ideal source. A channel test describes the contrast available from one specific geometry. Absolute distance accuracy additionally needs independent measurements across the useful field. The model supports trying the channel test. The physical experiment and absolute accuracy remain unverified.

## Changes from the archived instrument

| Kept | New |
|---|---|
| One RP2040 console and two identical gradient plates, two copper layers each | [Firmware](firmware/) with finite 1, 4, 8, 16 or 24 echo trains, with up to 24 receive windows after one spatial encoding |
| Four trays holding 64 cubes, one 16-turn transmit and receive solenoid, plywood base, FDM frame, 15.8 mm nominal caddy bore | Smaller encoded region, measured scale and offset fit, full waveform recording and independent replay |
| The stationary T and A windings, the one-direction 5 V stepper and USB control | [Host](host/) with fixed views, multi-angle and 3D presets, signed reconstruction, reference checks and split-data tests |
| Original build drawings, firmware image, assembly models and historical sourcing | Independently measured test pieces, [actual-size layout](media/alignment.pdf), scan viewer, [two](media/slices.mp4) [films](media/depth.mp4) and numerical evidence |

A different PCB stack would not by itself change the spatial encoding. The new design first uses longer gradient pulses and more of the available echo signal. It requires the existing console to tolerate a longer train. This has **not** been established on real hardware. A failure of the analog or power checks could require a board change.

## What the simulations say

[![Side plane and corresponding cross-section through the simulated stepped tubes](media/slices.png)](media/slices.mp4)

| Preset | Time estimate | Ideal central response width | Complete repeat test |
|---|---:|---|---:|
| `detail`, fixed T–Z | 1 h 15 min | 0.97 mm, integrated through sample | 256/256 |
| `end`, rotating XY | 1 h 47 min | 0.94 mm, integrated along Z | 256/256 |
| **`slices`**, recommended first 3D | 7 h 35 min | 0.94 mm in XY, 1.82 mm in Z | 252/256 |
| `volume`, fine 3D | 7 h 59 min | 0.94–0.96 mm | 57/256 |
| `deep`, same fine grid | 15 h 50 min | 0.94–0.96 mm | 214/256 |

Repeated read-noise draws on **one simulated assembly**. The bright row along Z in the fixed projection, or X in an XY plane, must pass on the full scan and both interleaved halves, with an approximate full reference check. No real-world success probability follows from those fractions. In `slices` the 1 mm row **along Z** passed 0/256. With doubled read noise the X row fell to 21/256. The full-scan test for a 3 mm depth step is a separate experiment. It passed 253/256 in the expected direction and 254/256 with the step reversed. A separate [depth repeat test](output/depth-repeat.json) required each half of a scan to reproduce the same step. It passed 91/256 forward and 94/256 reversed. See the [complete results](output/slices.json).

The time estimate includes 5 s at each view and assumes a sustained repetition interval. Allow extra for setup, motion, USB and quality checks. Every powered test requires supervision. The 15 h 50 min setting is a time budget, with no permission for unattended operation.

The new field is roughly 10.4 mm across and 14.4 mm long for 3D. A 15.8 mm bore includes room for containment and support. Magnet uniformity and the encoded field can limit the useful sample further. Strong signal outside the encoded field can fold into the image.

## Try it without any hardware

Open [VIEW.html](VIEW.html) directly in a modern browser. It contains complex frequency samples and computes the displayed slice offline. [Experiment 02](VIEW.html#pattern-detail) shows the hidden pattern. In [experiment 09](VIEW.html#slices-step) move the depth slider between −4 mm and +4 mm. Switch to XZ and try the Z row to see the orientation limit.

The commands below start in `extra/millimeter` in an extracted package. Preserve the folder structure for the companion modules in `extra/console`. Use Python 3.11 or newer. The test environment used 3.13 on Linux.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r host/requirements.txt
python host/mm.py list
python host/mm.py plan detail
python host/mm.py plan slices
python host/mm.py preview detail-z --out my-example
python host/mm.py preview slices-step --out my-slices
```

Open `my-example/image.png` or `my-slices/image.png`. The signed reconstruction is in `linear.npz`. Run `python host/mm.py preview` to list the supported examples. Every output folder must be new.

Within `mm.py` only `probe` and `scan` can access an instrument. The operator must supply the specific port and actual tuning measurements. Read [BENCH.md](BENCH.md) before considering any physical work. Do not use the packaged simulated calibration on a real scanner.

## Purchase and safety

This is a nonclinical inanimate-object experiment. The [original order hold](../../.backplane/review.md) still applies. The exact U4 flash, fully populated fab preview, magnet lot, open CAD changes, mechanical retention and electrical margins remain unresolved. The new timing adds further RF, current and temperature checks. The software cannot qualify those conditions. No PCB, component selection, retail cart or fab order was changed for this study.

[Saved hardware](../../README.md) · [Original build guide](../build/build-guide.pdf) · [New host firmware](host/millimeter.uf2) · [Original firmware](../console/leaf.uf2) · [Engineering checks](validation/release_mm.py)

