# Bench protocol for the 1 mm experiment

**Engineering hold. No fabricated or energized unit has been verified. This is a proposed test sequence for a qualified builder.** A passing script only evaluates the supplied data.

Use the [original build guide](../build/build-guide.pdf), [safety and manufacturing review](../../.backplane/review.md) and [new study](media/guide.pdf) together. The original guide covers mechanics, wiring, measurements and the single-echo instrument. Use the new host and UF2 together for the multi-echo work. Keep the two sets of raw files separate.

## 1 · Release conditions before powered operation

- **No humans or animals.** Only small, inert, sealed, nonmetallic specimens. No testing of implants or medical use. Restrict access around the permanent magnets even with power disconnected. Strong magnets can trap fingers, shatter or draw metal tools into the assembly. People with implanted or body-worn medical devices must stay clear. An experienced builder needs containment, a restraint fixture and a protective barrier. Review [magnet handling](https://www.supermagnete.de/eng/safety-neodymium) and [static-field and RF risks](https://www.fda.gov/radiation-emitting-products/mri-magnetic-resonance-imaging/benefits-and-risks).
- **Resolve the original holds.** Confirm the exact U4 flash lifecycle, each keyed part and active device in the fab’s placement preview, the magnet dimensions, grade, pole directions and lot. Match the saved model to the active editor state. The saved STEP has 200 mm ties. Use the documented **205 mm** finished brass tie length only after confirming engagement and clearance. No part changes have been approved.
- **Test the empty mechanics first.** Keep magnets packed. Use the [fit gauges](../print/01-gauges.3mf), measured bore, [pin and shim procedure](../build/retention.pdf) and a dry dummy with the final outer dimensions. Check the cap, guard, shaft, clearance, leads and restraint through all positions. There is no cover sensor, no position sensor and no independent interlock. Leave the motor unconnected for the stationary demo.
- **Isolate both USB and DC and verify discharge** before moving a specimen, changing a jumper, touching wiring, changing a probe or opening the guard. The magnets remain active. Remove all loose tools from the magnet area. Keep liquid separated from the electronics with a tested second barrier. Do not use a press fit or a printed wall as the sole leak barrier.
- **Instrumented electrical review comes first.** The 5 V input does not bound the RF tank voltage. The model predicts approximately 34 V peak, with potentially higher transients. An RF-qualified supervisor must establish safe containment, legal emissions, rated test equipment, load and fault protection, current limiting, thermal limits and an accessible independent power cutoff. Check USB back-power, jack polarity, the supply at U5, the two 3.3 V rails, detector response, ADC reference, switching overshoot, driver reverse voltage, capacitor AC stress, receiver recovery and common grounding under actual load. F1, software limits, a watchdog and a plastic guard cannot establish safe operation.
- Stop on abnormal current, temperature, sound, smell, motion, RF leakage, clipping, drift, liquid, a communication failure or unexpected detector readings. Stop at the independent cutoff when needed. A finite shot or motor operation can continue after a host interrupt. Verify isolation before approaching. Never leave a running prototype unattended. Elapsed scan estimates do not grant any safety margin.

### Pulse rating screen

The [calculated loads](output/loads.json) use a model of winding resistance, inductance and clamp decay. At the modeled high-current corner, R51 sees about **1.28 W** during a pulse against a 1 W continuous rating. R54 sees about **2.23 W** against 2 W. The average over 300 ms can be quite low while the instantaneous load remains high. Confirm repetitive pulse curves or obtain component-specific approval for the actual voltage, current, time, duty cycle, ambient and mounting. Single-event overload tests cannot establish the repetitive rating. Hold the build if these margins cannot be established.

From `extra/millimeter`, copy [load-worksheet.json](host/load-worksheet.json) to a lab record. Fill it with measured bounds including uncertainty, in the units given by the field names. T and A currents are upper bounds for each path. The path resistances are lower bounds on the **whole** conducting paths. `RF_A_rms_during_upper` and `tank_V_rms_during_upper` are RMS values during the burst. Use an upper absolute RF peak including transients and an upper temperature at the hottest relevant component. Run `python host/load_check.py my-loads.json` offline. Flags require investigation. Even with no flags the tool reports `release: false`. See the [rating sources](validation/ratings.json), [driver datasheet](https://www.ti.com/lit/ds/symlink/ucc27614.pdf) and [converter datasheet](https://www.ti.com/lit/ds/symlink/adc08100.pdf).

## 2 · Prepare the test pieces away from the scanner

Use [the 1:1 A4 sheet](media/alignment.pdf) for staging. Disable page fitting. Check the 100 and 50 mm bars, then use an independent calibrated optical scale for the real dimensions. Keep paper, metal rulers and measuring tools out of the magnet area. The sheet shows layouts and datums. It cannot certify the interior of a sealed tube.

Facing the cap, **+X** points to your right, **+Y** is up and **+Z** points toward you. X follows the main field. The stationary winding T mostly encodes Y with a small X contribution. A encodes Z. Centre the finished pack **56 mm from the rear** of the caddy. Mark its orientation with verified nonconductive materials. Use the [fit calculations](output/assembly.json) only as nominal geometry.

| Finished insert | Proposed contents | Maximum overall X × Y × Z | Nominal radial room |
|---|---|---:|---:|
| Stationary bright row | Three separate 1 mm ID × 2 mm OD tubes, 8 mm liquid length, axes parallel to X, row along Z | 13.2 × 6.2 × 13.2 mm | 0.61 mm |
| Calibration | One 2 mm ID × 3 mm OD bore with 8 mm of the same liquid along X, at six surveyed positions in Y and Z | 11.8 × 8.4 × 8.4 mm | 0.66 mm |
| Pattern or dark rods | Sixteen 1 mm bores on a 2 mm square pitch, or one oil cell with three inert rods | 11.8 × 9 × 9 mm | 0.48 mm |
| Stepped tubes | Three 1 mm bores parallel to Z at X = −2, 0, +2 mm, Y = 0 | 7.5 × 4 × 16.8 mm | 3.65 mm |

All sizes include seams, spacers, closures and secondary containment. The diagonal across X and Y must clear the smallest actual caddy diameter. For example, the pattern needs a nominal 14.84 mm. A 0.4 mm undersize bore leaves only 0.28 mm on each side before other errors. Avoid the caddy joint, cross-pin and cap. The sample must not move inside its restraint when gravity changes direction.

**Simple bright row.** The test pieces are a specification, not a stocked sealed assembly. Request presealed nonmagnetic and electrically insulating capillaries. The [example tubing](https://ptfetubeshop.com/en/product/ptfe-tube-1mm-x-2mm/) is only a dimensional lead. Its nominal dimensions are insufficient for a metrology claim. Each active column contains roughly 6.28 µL of oil. A 12 mm finished tube with an 8 mm active middle leaves 2 mm per end for qualified seals. Use a matched, dry central tube for the negative control. Avoid bubbles, leaks, ferromagnetic closures, pigments or fillers with an unknown signal. Ordinary adhesives may not bond to PTFE. The design assumes a proven sealing process. It never requires heating fluoropolymer.

For a simple support, centre the 12 × 6 mm group between thin nonmetallic spacers cut to a 13.2 mm square, in the XZ plane. A 12 × 6.4 mm cutout can register the group with nonconductive backing. The maximum finished thickness along Y is 6.2 mm. Restrain and contain it within that envelope before loading. Use a dry duplicate first and examine a blank support for signal. A 90° turn of the square in its own plane, **before installing it**, puts the tubes along Z and the row along X for the end and volume experiments. This is separate from the motor rotation about Z.

**One-cell alternative.** The easier fill is an 8 mm long, 7.6 mm diameter cylinder of oil with three independently measured, straight, 1 mm nonmetallic rods at 2 mm pitch. In the fixed view they run along X and lie in a row along Z. Hold them parallel in matched nonmetallic end supports and fully contain the entire cell. The rods must give negligible signal at the echo time. Test them separately. Use `--dark` with the signed five-site test, then repeat with two rods and none. Avoid treating dyed fishing line as a verified nonmagnetic material or as an accurate diameter standard.

**Stepped test.** Align all three tubes along Z. Put the outer liquid centres at Z = −1.5 mm and the middle centre at +1.5 mm. The three 8 mm liquid columns now overlap at Z = 0. Only the outer columns reach −4 mm, and only the centre reaches +4 mm. Make a reversed pack with those signs exchanged, plus a level pack with all three centred at Z = 0.

**Blind pattern.** All sixteen X-oriented tubes stay present with at least three containing liquid. Label the orientation on the outside and hide the contents without metal. This option needs smaller closures than the first test. The complete transverse length must fit within 11.8 mm, so an 8 mm active tube with a total length of 11 mm leaves just 1.5 mm per end before outer containment. Use it only with proven closures and adequate fit. A helper should keep the fill map until the saved result is frozen.

### Determine the actual feature sizes

Copy [edge-survey.csv](host/edge-survey.csv). Measure the two projected boundaries of each bright channel or dark rod along the test line, increasing from feature 1 to 3, in millimetres. Use the independently registered origin. Include perspective, scale, registration and variation over the active length in `edge_error_mm` as a positive conservative bound **per edge**. The template is intentionally blank. Save the optical record.

```sh
python host/mm.py survey measured-edges.csv
```

A width with independent edge bounds e has an upper bound of measured width + 2e. Each gap uses one edge from each neighbour. A measured 1.00 mm bore with ±0.01 mm per edge supports at most a 1.02 mm bound. Use the actual numbers in any claim. The program reports separate booleans for widths and gaps. Numerical peak separation and physical size are separate decisions.

## 3 · Establish the signal and calibrate

The following command examples are for an already qualified test setup. Start from `extra/millimeter` with the environment described in the [readme](README.md). Use a separate data directory with enough free space and a backup. Set `PORT` to the identified USB CDC device. `F` means measured proton frequency in hertz and `P` the measured 90° pulse duration in whole microseconds. The example uses a POSIX shell and deliberately supplies no defaults.

1. Complete the [field check](../build/field-check.pdf) and the [single-echo procedure](../console/README.md), including receiver-only noise, measurement of tuning, a blank and a secured larger water test object. Follow the [two-delay test](../build/echo-test.pdf) and test translation and return at one angle. Check that the peak follows the predicted echo delay and the position shift, and that it disappears when the liquid is removed. An LC resonance or a pulse transient alone is insufficient. Calibrate power and detector headroom. Resolve drift, clipping and pickup first.
2. With the drive supply isolated and the documented firmware procedure, choose [millimeter.uf2](host/millimeter.uf2) for the new host. The old [leaf.uf2](../console/leaf.uf2) is the fallback for the original console. Use the actual 12 MHz RP2040 board and supported flash. The new image preserves the original single-shot commands. Recheck USB, baseline, power and the single-echo evidence after any firmware change. `mm.py` checks the `CAPS` reply before arming.
3. At zero gradients prove a single echo in the new timing, starting with the larger calibration charge. Increase through 4, 8, 16 and 24 echoes only after confirming current, recovery, RF containment, pulse heating and detector margin at each stage. The first echo is at 6.6 ms for `detail` or 7.4 ms for `slices`. Each refocusing pulse is twice `P`. The firmware train range is 20–60 µs for `P` and 1.1–2.0 MHz for `F`. Never clip a measured setting to fit the firmware.
4. For a screening pilot take matching runs with the empty holder and the positive liquid pack. Make one independent acquisition at a time. An empty holder is expected to lack a reference. A wet signal must stand above that blank. Check the center amplitude and phase, per-window clipping, common-mode pickup, actual repetition timing and spectrally narrow interference. Power down for every load change. Start with short supervised checks before any long run.

**Example command forms for a qualified setup only.** `--covered` is an operator assertion. It cannot sense the guard. Use distinct folders for each test. No command in this document is run automatically.

```sh
python host/mm.py probe detail --port "$PORT" --hz "$F" --width "$P" --covered \
  --echoes 1 --pairs 16 --out first-echo
```

After the staged checks, the 24-echo blank and wet probes for the chosen specimen can be compared offline. The following two captures require separate setups.

```sh
python host/mm.py probe detail --port "$PORT" --hz "$F" --width "$P" --covered \
  --echoes 24 --pairs 256 --out empty
```

```sh
python host/mm.py probe detail --port "$PORT" --hz "$F" --width "$P" --covered \
  --echoes 24 --pairs 256 --out wet
python host/mm.py pilot-check empty wet
```

The pilot compares positive and negative excitation phases, estimates the standard error and requires a wet-minus-blank ratio of at least five, small blank response and consistent signs in both halves. It screens the expected reference amplitude at the planned averaging count. It cannot establish spatial detail. Use the **actual** intended preset and TR when comparing with an imaging run. If `pilot-check` shows a slow link, revise `--tr` consistently on all relevant probes and scans and repeat. Recalculate the estimated time with `plan`.

### Scale, offset and blind position

Use the single **2 mm ID × 8 mm** calibration column along X at six independent placements. Disconnect both power sources and verify discharge between placements. Record *measured* Y and Z in a copy of [placements.csv](host/placements.csv). Paths are relative to that CSV. The intended offsets in mm are (0, 0), (−2.2, 0), (+2.2, 0), (0, −2.2), (0, +2.2) and (+1.6, −1.6). Reserve the last position as a holdout. More independent holdouts are allowed. Keep the tuning, fixture and orientation fixed.

```sh
python host/mm.py plan cal
python host/mm.py scan cal --port "$PORT" --hz "$F" --width "$P" --covered --out cal1
```

Repeat at each new measured position using `cal2` through `cal6`. The following commands are offline.

```sh
python host/mm.py calibrate placements.csv --out my-calibration.json
python host/mm.py plan detail --cal my-calibration.json
```

Each calibration acquisition takes about 6½ minutes before setup and transfer overhead. The first five fit the two gains and offsets. The software rejects a repeated raw capture, an ill-conditioned arrangement, wrong gradient direction, large apparent gain errors or a residual above 0.25 mm on **either** axis of any fit or check point. Use the actual optical error bounds when evaluating that margin. The fit assumes a fixed small X contribution to T. It does not identify a full 3D field, nonlinear warp, motor angle or runout. Verify the signed axes again with a displaced phantom.

## 4 · Record the result and controls

For the primary test use `detail` with equal settings and a preselected Z line through the measured column centres. The default transverse offset is zero. Keep the caddy stationary. Check the projection includes all the liquid and excludes signal outside the 10.4 mm field. Allow about **2.21 GB per detail raw file** and additional space for the analysis and backups. Only start a long run after the actual repetition rate and thermal margins are established.

```sh
python host/mm.py scan detail --cal my-calibration.json --port "$PORT" \
  --hz "$F" --width "$P" --covered --out first
python host/mm.py verify first --out independent-replay
python host/mm.py check first --axis Z --survey measured-edges.csv --out first-check.json
```

Review `first/view.html`, the signed line, the phase-sensitive signal and the quality records. Acquire independently reloaded positive, missing-middle and uniform-fill runs as `reload`, `missing` and `uniform`. A uniform positive control for bright channels can be a single filled 4.8 mm diameter × 8 mm long cylinder along X. For the dark test use the same oil cell with no rods. Also check a single bright channel separately. If a control is too weak to establish a phase reference, record that failure. A stopped scan is **not** evidence that the control was correctly identified.

```sh
python host/mm.py qualify first reload missing uniform \
  --placements placements.csv --blank empty --liquid wet --axis Z \
  --survey measured-edges.csv --out assessment.json
```

Add `--dark` to both `check` and `qualify` when assessing the rod sample. If the surveyed centreline lies off the origin use the appropriate `--offset X_OR_T Y Z`, with the tested coordinate itself zero and the coordinate along the unobserved direction zero. Set these **before** imaging. A matching file digest, origin and geometry identify comparable records, with no way to verify which object was inserted. Keep independent photographs and a log. The fresh loading must place the same object at the same surveyed line within measured repeatability.

The combined screen checks a clean reference, distinct records, consistent settings, agreement with the independently refitted calibration, both positives on all three profiles, and a negative result on **every** profile of both controls. It reports the survey separately. Check the separate single-channel and translation evidence manually. `physical_release` stays false. If the score passes but the geometry is outside the bound, report the measured geometry. Never label it as a verified 1 mm limit.

A `check` or `qualify` failure is useful evidence. Keep the complete run. Identify the cause before repeating. The command-line exit status is 1 on an input or acquisition failure, 2 on a flagged or inconclusive test where applicable, and 0 on normal completion. Read the actual report and review the data, including any indeterminate result. For example, `survey` prints dimensional limits and `depth-check` reports both possible step directions. Neither command can decide whether the sample was correctly made.

## 5 · Demonstrate hidden contents and depth

**Blind array.** Keep T horizontal, +Z up in the saved fixed projection. The decoder reads left to right with increasing T, from the +Z row to the −Z row. Provide the surveyed pitch, shift and angle in the T–Z image frame. A positive angle rotates +T toward +Z. This example uses a previously recorded `detail` run with geometry quoted from a synthetic example. Replace the three geometry settings with the independent measurements.

```sh
python host/mm.py pattern array-run --pitch 2.02 --offset 0.15 -0.17 --twist 2.6 \
  --out sealed-answer.json
```

`#` is bright, `.` is dark and `?` is unresolved or inconsistent. A cell needs a definite decision on the whole and both alternating data sets. Retain all disagreements. Compare with the hidden answer only after saving the results.

**Motorized views.** Start with unpowered fit, then a short, separately supervised motion test following the original guide. Measure the actual forward half steps per revolution and signed direction as seen from the cap. +1 is counterclockwise. Verify the initial take-up, the angle after take-up, runout, released motor drift, lead clearance and that the insert follows the barrel at every stop. The step count records commands. Check motion independently. The motor turns only between views. It is switched off before the 5 s settling interval. Do not start a motion preset if restraint or measured indexing is uncertain.

```sh
python host/mm.py plan slices --cal my-calibration.json --steps "$STEPS" --direction "$DIR"
```

For the proposed 3D demo, qualify the actual `slices` probe timing and thermal run separately. Use the same `scan` form as above with `slices`, measured `--steps` and `--direction`, and a fresh output folder. Do not transfer a stationary pilot result to this sequence. The 18 motor positions span a half revolution after the initial take-up. A full `slices` run needs about 13.42 GB for raw records, plus analysis and backup space. Acquire three independent runs with the three stated geometries and a logged initial physical orientation.

```sh
python host/mm.py check step-forward --axis X --survey stepped-edges.csv --out step-row.json
python host/mm.py depth-check step-forward --out forward.json
python host/mm.py depth-check step-reversed --out reversed.json
python host/mm.py depth-check step-flat --out flat.json
```

The expected full-scan decisions are `middle toward cap`, `outer pair toward cap` and `inconclusive` for the level control. Require both positives to reverse, the level control to lack a consistent step and a fresh loading to repeat. The full-scan decision and the agreement across both splits are reported separately. An inconclusive split weakens the evidence. These tests concern a **3 mm displacement**. A 1 mm limit through Z needs the fine scan and a separate test along Z. It is not demonstrated by thicker slices.

## 6 · Preserve the evidence

Each run has `run.json`, `wire.bin`, `quality.json` and `measurements.npz`. The image export contains `image.png`, `linear.npz`, `analysis.json` and a standalone `view.html`. The host writes an image only after completion and raw replay. Keep the whole directory and a second copy, together with the external survey, identity, component temperatures, actual runtime and all failed attempts. A changed or partial run cannot be resumed as an intact acquisition.

A defensible statement after a successful physical test could read “We separated three liquid channels of [measured width ± uncertainty], on [measured pitch], in a [duration] projection through [liquid length]. The two gaps persisted in the repeat and disappeared as expected in the controls.” A simulation must always be described as a simulation. Do not claim general 1 mm spatial accuracy or guaranteed 3D detail on that evidence.

