# Engineering evidence · mm-2

**All images and all reported detection counts here are synthetic.** No real console, magnet pack, gradient current, print or measured T₁ or T₂ was available. Every numerical test can be wrong in the same direction if a shared physical assumption is wrong. The [bench protocol](BENCH.md) states what a live demonstration must establish. The design is on hold for manufacturing.

[Saved hardware](output/hardware.json) · [Run explorer](VIEW.html) · [Design PDF](media/guide.pdf) · [Bench record](media/guide.pdf#page=11) · [Order review](../../.backplane/review.md)

## 1 · What changed

The archived model has about 36.09 mT at the centre, or 1.5365 MHz for protons. The ideal centre frequency differs from the simulated imperfect pack. The frame, magnetic circuit, 16-turn solenoid, console and two identical gradient boards carry over unchanged. T produces a transverse encoding mostly along Y, A along the bore Z. Turning the specimen changes the transverse direction in specimen coordinates. The mechanical advantage of the first demo is that its T–Z projection needs no rotation.

The original overnight model used a 20 × 20 × 24 mm field, 16 angles, 13 radial and 15 axial samples. For the same three narrow oil columns, the estimated unsigned point response at half maximum was 2.42–2.51 mm before optional Gaussian smoothing. Its median central reference SNR was about 0.69. [Calculation and assumptions](output/comparison.json) · [Comparison](media/comparison.png). The two volume images in this comparison omit **read noise** to isolate the effect of spatial encoding. The third panel is a noisy stationary projection. The [noisy comparisons](media/channels.png) and interactive viewer show why the fine volume is difficult.

The new design changes the pulse timing, averaging and field of view. A phase-encoding impulse produces `k = γ G t` in cycles per metre when γ is in Hz/T, G is in T/m and t is in seconds. A smaller field and a longer available impulse let the scan sample larger spatial frequencies. The material still has to produce enough coherent signal there. See the [spin-echo single-point imaging literature](https://pubmed.ncbi.nlm.nih.gov/19307140/) for related background. This implementation uses its own phase cycle and measurements. That paper does not validate this instrument.

| Mode | Angles × radial × axial | Pairs per nonzero point | Pairs per reference | TR, s | First TE, ms | Frames | Nominal minutes | Raw file, GB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cal | 1 × 7 × 7 | 8 | 128 | 0.30 | 6.6 | 1,280 | 6.48 | 0.19 |
| scout | 1 × 15 × 15 | 6 | 96 | 0.30 | 6.6 | 3,072 | 15.44 | 0.45 |
| detail | 1 × 15 × 15 | 32 | 144 | 0.30 | 6.6 | 14,912 | 74.64 | 2.21 |
| water | 1 × 15 × 15 | 16 | 128 | 1.75 | 6.6 | 7,680 | 224.08 | 1.14 |
| plant | 1 × 15 × 15 | 20 | 256 | 0.60 | 6.6 | 9,984 | 99.92 | 1.48 |
| end | 22 × 17 × 1 | 18 | 96 | 0.30 | 7.4 | 21,120 | 107.43 | 3.12 |
| slices | 18 × 17 × 11 | 12 | 144 | 0.30 | 7.4 | 90,720 | 455.10 | 13.42 |
| volume | 18 × 17 × 21 | 7 | 80 | 0.30 | 7.4 | 95,472 | 478.86 | 14.12 |
| deep | 18 × 17 × 21 | 14 | 144 | 0.30 | 7.4 | 189,792 | 950.46 | 28.07 |
| wide-side | 1 × 21 × 21 | 16 | 128 | 0.30 | 7.5 | 14,592 | 73.04 | 2.16 |
| wide | 23 × 23 × 21 | 4 | 80 | 0.30 | 7.5 | 96,048 | 482.16 | 14.21 |

Each view has two extra zero-gradient reference blocks around the noncentral points. Frames = 2 × angles × [(radial × axial − 1) × pairs + 2 × reference pairs]. Nominal duration adds 5 s per view. USB, motor travel, setup and recovery from any failure can add time. Raw file sizes include the 80-byte frame record. `list` shows just the ADC payload. All image presets use 24 echoes per shot, giving 147,840 bytes per shot at 22 MS/s. At the target 300 ms interval the link must carry 0.493 MB/s averaged over the shot, and at least 0.570 MB/s in the time left after the longest physical sequence. Allow additional time for CRC, framing, command preparation and host processing. This throughput is unmeasured.

## 2 · How a measurement becomes an image

[Pulse compiler](firmware/sequence.c) · [PIO](firmware/scan.pio) · [Device code](firmware/main.c) · [Acquisition and replay](host/session.py) · [Frequency coordinates](host/encoding.py)

- Excite once. Switch either gradient path before or after the first refocusing pulse to choose the effective sign. Both paths use forward current. The first echo is at twice the initial delay. Subsequent 180° pulses are centred midway between echoes, spaced 1,400 µs apart after the first echo. No further spatial gradient is commanded within the train.
- The eight refocusing quadrants `Y Y X Y X X Y X` repeat three times. Initial pulses alternate +X and −X between shots. Commands, carrier, detector and timing limits are checked. The RF run lengths follow a 32-bit phase accumulator at 132 MHz. Very short high slivers at burst edges can be omitted. This is a finite controller test, with no board connected.
- Keep 140 µs before and after each echo. A 240 µs least-squares fit uses cosine, sine and a constant offset. The stored spatial convention is the negative Fourier exponent. Phase-difference pairs suppress static pickup. A central reference estimates the common RF phase independently at each orientation. The code compensates for sign and complex conjugation on alternating echoes. Its fixed weighting decays with an 80 ms time constant. [Train reducer](host/combine.py) · [Checks](host/integrity.py).
- For a projection use a direct Fourier sum. For multiple angles include a radial density factor. Both use a fixed mixture of rectangular and Hann weights with 56% taper. No learned reconstruction, sparsity prior, object mask, peak snapping or control subtraction enters the image. Signed real and imaginary arrays survive. The display clips negative intensities to black. The profile keeps negative values.
- Pulse widths are whole microseconds with a fitted small edge correction. The actual field model is nonlinear. The reconstruction fits only scale and offset from five placements and reserves an independent check. [Fit](host/calibrate.py) · [Simulated example](output/synthetic-calibration.json). The measured position error in the example is an apparent error in the model. Supplied calibration positions in this test have no metrology uncertainty.
- The quoted **ideal width** is the central full width at half peak of the sampled Fourier operator including its actual taper, pulse rounding and density compensation. [Operator and tests](host/profiles.py). It excludes field variation, signal, motion and noise. The 0.612 mm nominal transverse interval in `volume`, the 0.686 mm axial interval and the much denser browser display grid are not independent measurements of resolution.

For each declared bright row, test the signed line over ±4 mm at 0.04 mm increments. Require exactly three peaks at least 3σ high with 2σ prominence. Each must lie within 0.4 mm of its surveyed centre. Each valley must be at most 70% of the lower adjacent peak and at least 3σ below it. The repeated-pair variance is propagated through the linear weights. This estimates signed read noise under approximately circular and independent errors. It cannot characterize all correlations, common-mode responses or drift. A separate [dark test](output/voids.json) instead compares five surveyed rod and liquid sites. Each interposed liquid reading must exceed 5σ and both neighbouring rods by at least 3√2σ. Each rod must be below 75% of adjacent liquid signal.

The 1 mm diameter and 2 mm centre spacing follow the idea of a high-contrast hole array. See the [ACR phantom guidance](https://www.acraccreditation.org/-/media/ACRAccreditation/Documents/MRI/ACR-Large--Med-Phantom-Guidance-102022.pdf#page=16) for background. The sample, scoring conditions, field size and scanner here are different. No clinical standard, certification or ACR pass is claimed.

## 3 · Interpreting the experiments

[Forward solver](validation/forward.py) · [Spin propagation](validation/spins.cpp) · [Magnet model](../engineering/magnet.py) · [Winding response](../engineering/results/gradient-pulses.json) · [RF model](../engineering/radio.py)

The mean signal uses finite magnet cuboids plus a dipole correction for manufacturing spread. The selected case is the median field span from 300 artificial packs. The model assumes independent standard deviations of 1% in magnet strength, 1° per rotation component, 0.15 mm in centre placement, 0.13 mm in tray height and 0.15° in tray rotation. It uses winding fields, the approximate impulse area of an RL path with a clamp, circular RF loop fields, synthetic runout, finite RF pulses with symmetric relaxation splitting and residual magnetization between shots. The numerical oscillator restarts on each shot. The input flux, RF driver impedance, noise spectrum, coil losses, field perturbations, T₁, T₂ and material signal density are **assumptions**.

For oil, two effective pools have relative weights of one third and two thirds, recovery times of 41 and 152 ms, and transverse decay times of 40 and 140 ms. The total relative hydrogen signal factor is 0.925. These rounded model inputs are informed by [low-field measurements near 2 MHz](https://pmc.ncbi.nlm.nih.gov/articles/PMC8532151/#fig2). The values have not been measured in the proposed liquid at this frequency. Oil choice, packaging, walls and temperature can change them. The modeled water case has T₁ = 3 s and T₂ = 0.35 s. Its longer recovery explains the much slower preset.

### Evidence by question

| Question | Saved analysis and limits |
|---|---|
| Can the solver propagate the pulses? | [Convergence](output/convergence.json) compares three independent integrations using matrix exponentials of the affine Bloch equations. CPU relative L₂ errors were below 0.024%. Increasing spatial integration from 12,672 to 69,120 samples moved the profile by at most 0.022 estimated standard deviations in the three checked cases. Model inputs are shared. |
| Are the axes correct in software? | [Axis test](output/axis-wire.json) starts from plotted copper, laboratory-frame point spins and synthetic voltage. Across six cases including opposing motor conventions, the worst axis error was about 0.056 mm. This is a high-signal ideal-point regression only. |
| Does the full line separate? | [30-case study](output/trials.json) uses 256 read-noise draws per nominal case at seed 98541. It refits phase and evaluates a preselected signed line. The image example uses seed 626 throughout, including failures. [Earlier exploratory data](output/initial-trials.json) predate the final oscillator and pulse-relaxation model and are excluded from the quoted results. |
| Does the result survive splitting? | [Repeat test](output/repeat.json) uses a separate seed 43172. It samples two independent read-noise streams and their combined variance, refits phase in each split, and checks an approximate full reference-amplitude cutoff. The splits share mean signal and systematic errors. The code used during hardware replay tests additional criteria. |
| Why thicker slices? | [Exploratory sweep](output/slice-options.json) compared 7–19 axial encodings. [Final evaluation](output/slices.json) uses fresh noise seeds, 11 axial codes, 12 pairs and 144 reference pairs per end. The added signal along Z helps the XY row, with lower resolving power through depth. At 1.5× noise the X row fell to 159/256 and at 2× to 21/256. With combined errors the stepped case failed both the repeat and depth criteria in all 256 trials. |
| Can it tell a 3 mm depth step? | [Fine grids](output/depth.json) gave 33/256 and 170/256 correct orders in the full-scan direction test for `volume` and `deep`. [Thicker slices](output/slices.json) gave 253/256 and 254/256 in forward and reversed tests. The flat X row gave zero in either direction. Three preselected differences at ±4 mm must have the right sign and exceed 3√2σ. This is a different test from the alternating-pair channel check. |
| Can it find small isolated objects? | [Compact features](output/localized.json) includes a separate physical 2 mm reference column. In `deep`, three 1 mm spheres passed the split test 46/256 times and three 1 mm cubes 174/256. Isolated spheres alone had an inadequate reference. The longer exploratory case has no operator preset. |
| How well does the simple projection survive a wrong answer? | [Controls](output/repeat.json) show 7/256 apparent positives on the full stationary line with the centre tube missing. Requiring both splits reduced that count to zero. A level fill and a single channel also gave zero complete positives. The live comparison is stricter still, flagging even one false positive among any control profiles. |
| Can an opaque rack hide the answer? | [Random patterns](output/patterns.json) used 512 distinct masks, 3 to 15 wet sites. Geometry is known. The fixed rule compares each site to the larger of 3.5σ and 47% of the mean of the three brightest sites. A one-σ ambiguity zone, three clear positives and unanimous odd/even agreement are required. No image library is searched. The ideal placement yielded 107/512 in `scout`, 512/512 in `detail` and 273/512 at twice the noise for `detail`. The 3° tilt and 2.03 mm pitch case gave 408/512, recovering 512/512 with an imperfect independent survey. No drift or reference veto in this mask study. [Development data](output/patterns-development.json) are separate. |
| How easy is the one-cell alternative? | [Rod test](output/voids.json) models complete liquid displacement, negligible rod signal and no separate susceptibility field. Stationary bright-background tests passed 256/256 against zero complete false positives on missing-rod and liquid-only controls. Reducing the effective displacement to 65% gave 236/256. |
| Would a plant specimen work? | The [pepper example](output/produce.json) uses an invented shape and assumed tissue properties. It illustrates the potential contrast of a large hollow space. The plant example and the original leaf video are not a prediction of leaf veins. |

### Mechanical and environmental limits

[Tube size stress](output/assembly.json) covers the assumed ±0.1 mm ID and OD bounds. All six stationary tolerance cases passed the line test 128/128 times. The 8-hour fine 3D result varied from 11/128 to 54/128 by geometry. A result on a 1.1 mm bore cannot verify the intended feature size. The [survey program](host/survey.py) keeps dimensional evidence separate.

The [indexing sweep](output/indexing.json) repeats three stop schedules with 160 parameter sets and two grip assumptions for each. Using a lined and positively keyed insert, none of 160 nominal-grip simulations exceeded 1.5° at the 18-position stops. Loose retention exceeded it in 59. These runs model five seconds of free settling, **not** hours of PETG creep. The new stop angles were also substituted into the image model. The same 18-position schedule is used for `slices`, `volume` and `deep`. Commanded steps alone cannot detect slippage. Refer to the [original mechanical analyses](../engineering/README.md).

The [fourteen artificial packs](output/magnet-lots.json) are deliberately spread over field-span ranks. With a fresh simulated fit, all returned 96/96 for the stationary full-line and approximate reference test. The 8-hour fine volume ranged from 76/96 to 86/96. These figures do not include a split-data veto. [Other supply strengths](output/strength.json) scale one pack through the reference and nine graded-cube cases. A different lot can also change the mechanical forces. The [original grading review](../engineering/results/grade.json) is still relevant.

[Signal variations](output/sensitivity.json) include pulse amplitude, field bias, positioning, gradient scale, repeated-shot timing, short columns, weak receiver and combined changes. The weak receiver case failed the fine 8-hour line-plus-reference screen 96 times out of 96. [Thermal drift](output/thermal.json) approximates −2,166 Hz per kelvin in steady blocks. At a 1 K change the 8-hour fine case passed only 43/128 times compared with 120/128 with no change. Stationary detail went from 128/128 to 6/128 at 1.5 K. The actual pack and temperature coefficient are unknown.

The model does not resolve a real RF drive waveform and nonlinear transmit switch, gradient supply interaction, eddy currents in surrounding conductors, induced heating, exact diffusion, magnetic susceptibility at boundaries, receiver compression, ambient coherent interference or ADC aperture timing. The 18-angle scan can exhibit angular artifacts, particularly away from centre and with large samples. A trigger-correlated interferer can survive averaging and mimic a repeatable signal. Check blanks, independent displacement, reversal, reload and raw data.

## 4 · Replays and their limits

[Reference checks](host/integrity.py) · [Raw format and replayer](host/session.py) · [Independent test comparison](host/qualify.py) · [Verification record](output/verification.json)

The test harness compiles the actual command dispatcher and sequence planner against a virtual console. It supplies simulated conversion bytes, motion counters and time. It does not exercise a physical USB link, actual DMA arbitration, analog hardware, energy or shaft motion. Raw temporary streams were checked in full before deletion. The package retains digests, results and reduced complex data. The real host preserves the original raw file.

| Check | Result and boundary |
|---|---|
| Clean build | Rebuilt with the recorded toolchain in a new directory. 171 UF2 blocks, 87,552 bytes. Startup CRC, vector table, RP2040 family, index, addresses and binary readback matched. The SHA-256 digest was identical. The ELF section sizes are recorded separately. Linker fit does not prove run-time stack margin. |
| Timing | 5,712 valid and 38 invalid C planner cases including edge conditions. Native AddressSanitizer and UndefinedBehaviorSanitizer run passed. The compiled PIO audit followed 10 traces and 542,876 receive bytes including flush. Check real clock, current, settling and aperture at the device pins. |
| Standard USB rehearsal | [Scout](output/wire-scout.json), [detail](output/wire-detail.json), [thicker slices](output/wire-slices.json), [fine volume](output/wire-volume.json), [long volume](output/wire-deep.json). Synthetic ADC carriers were held constant within each window, with phase-paired means from the spin model. Emulated full runs and replays completed. The selected fine 8-hour example fails the image criterion even though the data path passes. |
| Per-shot ADC | [Bright row](output/raw-three.json), [missing middle](output/raw-missing.json), [hidden pattern](output/raw-pattern.json). Each shot has its own spin history, 15 envelope interpolation nodes, modeled 0–1,200 µs command latency, carrier reset, quantization and 0.1 mV random-phase interference at a 1,473 Hz offset. The positive passed, the missing-middle failed the positive test, and the surveyed grid recovered all 16 cells. The unsurveyed grid retained uncertainty. |
| Depth with drift | [Middle forward](output/depth-wire-forward.json), [reversed](output/depth-wire-reversed.json), [level](output/depth-wire-flat.json). Three separate 90,720-frame multi-angle emulations additionally include modeled insert stop errors, up to 541.5 Hz drift, 1.5% RF amplitude change and 0.5% gradient change between views. All three passed the central X triplet on full and split data. The full depth decisions were correct in both directions. The level control was inconclusive as desired. Neither positive depth test survived both splits. |
| Repeated depth evidence | The [separate simulation](output/depth-repeat.json) with fresh noise, empirical variance and interleaved checks gave 249/256 forward on the full `slices` case and 91/256 across all profiles. The reversed case gave 254 and 94. The flat case returned zero steps of either sign. For the forward step the fine `volume` and `deep` scans gave 0 and 6 complete passes. This shows why repeated depth claims need extra care. |
| Complete operator sequence | [Commissioning rehearsal](output/rehearsal.json) with six simulated placements, an empty probe, a liquid probe, two positive loads, a missing-middle control and a uniform fill. All 68,352 frames were processed with 10.11 GB of temporary raw records. The holdout erred by up to 0.073 mm on one axis. The wet-minus-empty ratio was 9.39. Files replayed through `qualify` and `verify`. This was software emulation of calibration, loading and observations. |
| Web reader | [Browser test](validation/verify_viewer.py) checks 28 complex datasets, 56 case/plane combinations against a double-precision Fourier sum, six screen widths, offline navigation and export labels, including an emulated run on quality hold with JavaScript disabled. Maximum sampled discrepancy was below 10⁻⁶ mV. |
| Physical electronics | [Receiver-only test](output/receiver-recovery.json) used the saved OPA356 circuit and [manufacturer model](https://www.ti.com/lit/zip/sbom848). An imposed overload at CLIP with an assumed decay recovered in time for the test window. The second probe of 1 µV peak gave 6.14 mV peak to peak at the modeled ADC input. Exclusions, boundary supplies and open-node warnings are in the log. This is not a test of the actual tank, output driver, ADC or RF coupling. |

Each saved record carries a CRC, frame number, MCU time, detector peak, commanded step count and pulse metadata. Replay also checks file digests, record order, lengths, clipping, timing, reconstructed arrays and the absence of trailing data. The test suite injects byte corruption, bad counts, rail loss, incompatible firmware, malformed geometry, detector overflow, duplicate acquisitions and other faults. The files are for detecting inconsistent runs. Their integrity checks do not prove what was physically connected.

## 5 · Reproduce the checks

Use a working copy on Linux. Start in `extra/millimeter`. The **release check** uses only Python 3.11+ and the local package. Regenerating a numerical experiment updates its output in that copy, so compare against the original before rerunning any study.

```sh
python3 validation/release_mm.py
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r validation/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest discover -s validation -v
python validation/registration.py
python validation/verify_viewer.py
```

Tests use a native C compiler for stubs. The browser test needs Chromium on the path or a Playwright Chromium installation. The illustrated guide uses ReportLab and Noto Sans Regular, Medium and Bold in `/usr/share/fonts/noto` or the folder named by `MRI_GUIDE_FONT_DIR`. The films use FFmpeg with libx264. To rebuild the UF2, set `PICO_SDK_PATH` to the recorded SDK checkout with TinyUSB. Install the matching Arm embedded compiler, CMake, Ninja, Bash, C and C++ compilers. Use a fresh build folder. No upload is performed.

```sh
export SOURCE_DATE_EPOCH=1797724800
bash firmware/build.sh
python validation/mm_loads.py
python validation/axis_wire.py
python validation/indexing.py
```

The [RP2040 reference](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) describes the PIO, buffers and DMA used by the firmware. The acquisition image is `host/millimeter.uf2` with SHA-256 `10f3ef76deacf7d4b7d7c1d8d44c75b0bc81441c871b731035d498f4d5a9bc7a`. Check the [rebuild record](output/verification.json) for exact versions.

The CPU solver uses C++17 and OpenMP. `--cuda` selects CuPy on a compatible NVIDIA GPU. Omit the flag for CPU operation where supported. The two per-shot ADC scripts require CUDA. They are separate from routine host use. The primary numerical studies can take considerable time. The hardware models and generated copper in the shared project tree are required.

```sh
python validation/mm_study.py --cuda
python validation/repeat.py
python validation/depth.py --cuda
python validation/slices.py --cuda --explore
python validation/depth_repeat.py
python validation/hidden.py --cuda
python validation/voids.py --cuda
python validation/produce.py --cuda
python validation/localized.py --cuda
python validation/assembly.py --cuda
python validation/strength.py --cuda
python validation/stress.py --cuda
python validation/bloch_check.py --cuda
python validation/comparison.py
```

Set `WORK` to an existing scratch directory with ample free storage, preferably 40 GB or more for a single large run. A replay deletes the temporary raw stream after checking. The following jobs are offline.

```sh
python validation/rehearsal.py --cuda --temp "$WORK"
for p in scout detail slices volume deep
do
  python validation/full_wire.py "$p" --cuda --temp "$WORK"
done
for p in pattern three missing
do
  python validation/raw_pattern.py "$p" --temp "$WORK"
done
for p in forward reversed flat
do
  python validation/raw_depth.py "$p" --temp "$WORK"
done
python validation/figures.py
python validation/gallery.py
python validation/film.py deep
python validation/film.py slices
python validation/viewer.py
python validation/mm_guide.py
```

Floating-point differences across solvers and libraries can change individual near-threshold calls. These are engineering reproducibility tests, not a way to generate a physical-data certificate. The released checksum file describes the original packaged outputs. Rebuilt images, compressed containers, movies and JSON files may differ at byte level.

