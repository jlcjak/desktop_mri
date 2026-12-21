# Evidence for the prototype

**The files describe a design and simulated experiments. No physical scanner has been tested.** The most informative first tests are a timed water echo against a matched empty tube and a repeatable change in signal when the water moves. A plausible picture alone could be electrical pickup or a reconstruction error.

[Bench guide](../build/build-guide.pdf) · [Manufacturing review](../../.backplane/review.md) · [USB console](../console/README.md) · [Simulated scans](../scan-lab.html)

## What is expected to move

Viewed from the cap, +X points right, +Y up, +Z toward the viewer. The drive indexes the barrel about Z between acquisitions and releases the windings. The four magnet trays, both gradient boards and transmit/receive coil stay fixed. The plate on the left turns through 180° **during installation**. It stays there.

| Evidence | Main result | Still to check |
|---|---|---|
| [STEP comparison](results/pose-audit.json) · [Interference](results/interference.json) | 147 placements, 353 solids. All six nominal overlaps correspond to wood screws in the base. | Envelope checks cannot see soft insulation, a loose screw, an oversize plug or a protruding sample. The [drawing](../design/dimensions.json) and STEP are nominal. |
| [Loading](results/insertion.json) · [Rotation](results/motion.json) | 15,001 samples on the loading path. A simulated 16-stop tour finished at 360.020° after taking up play. | Measure the motor ratio, direction, settling and load drift. A commanded angle cannot detect a missed step. |
| [Stored animation check](results/frame-audit.json) · [Studio files](../studio/README.md) | All 1,350 frame times in three Blender scenes checked against placements, motion and the scripted loading path. The side camera stayed fixed. | These are rigid-body presentation poses. They omit assembly restraint, hand forces and the post-print pin. Elastic response and clearances are assessed separately. |
| [Drive sensitivity](results/motion-sensitivity.csv) · [Retention](results/retention.json) | With loose insert fit 59/160 modelled trials exceeded 1.5° at a stop. With a snug shim and pin, 0/160 exceeded it. | Prove retention with an inert dummy. Use the [lock drawing](../build/retention.pdf) on the bench. The blanks need a matched hole, a removable pin, shims and a securing band. |
| [Tie length](results/tie-stack.json) · [Tolerance study](results/substitutions.json) | 200 mm rods have little thread margin. None of the 50,000 trials per 205 mm case ran below the specified length check. | Cut four brass M4 rods to **205 mm**. Verify the actual stack, washers and nuts. The reference assembly uses 200 mm ties. |
| [Short paths](results/harness-short.json) · [Surface checks](results/harness-short-surfaces.json) | The short paths for the two 200 mm leads use approximately 155 and 165 mm. | Verify continuity by pin number, plug bodies, bend and lead retention. The longer presentation routes are optional. |
| [Grouped beds](results/print-beds.json) · [Individual slices](results/slices.csv) | 18 STL designs. 38 installed pieces and three aids. Fourteen 3MF layouts run 20 times in total. Slicing predicted 109.5 hours and 995 g. | Select the actual printer profile and reslice. Inspect the first [gauge pair](../print/01-gauges.3mf), about 83 minutes and 12 g, before long prints. |

### Why fit matters

[The clearance study](results/fit.json) uses assumed distributions for extrusion, bore shrinkage, scale and alignment. The nominal lined journal has 0.74 mm **diametral** clearance. With ten fit checks, the model accepted 18,770/50,000 uncorrected examples and 49,943/50,000 calibrated ones. These fractions describe synthetic inputs. They cannot establish a real printer's success rate.

[Elasticity](results/elasticity.json) and [the paired stands](results/paired-frame.json) use tetrahedra from the saved STEP, directional stiffness, two mesh sizes and a softened support case. For the base case the maximum modelled relative bearing shift is 0.229 mm. [Adding print errors to frame flex](results/loaded-fit.json) makes the result sensitive to loading. At the strongest graded corner with an extra one-sided perturbation, 8,338 of 50,000 examples fell below 0.06 mm of effective radial clearance. The corresponding normally supported case had 43. Recheck the fully restrained structure with the motor uncoupled. The model cannot certify adhesion, creep, stress at a layer defect, temperature, impact, the fixture or a safe handling load.

## Magnet and receiver

* The [64 positions and directions](results/pole-map.csv) are checked against the assembly transforms. At an assumed 1.24 T remanence, 10 mm cubes give 36.087 mT at the centre, about 1.53651 MHz for protons. [Forces](results/magnetic-loads.json) reach 12.86 N across the middle interface with the trays seated. Forces on loose magnets can be much greater.
* [All tray orientations](results/polarity.json) were checked. A wrong tray can physically fit. The [five-reading test](../build/field-check.pdf) flagged all 18,000 simulated whole-tray reversals and none of 1,200 correctly aligned packs in [one error model](results/field-trials.json). Each cube still needs a pole check. A centre measurement alone does not measure field uniformity.
* The [graded alternative](https://www.supermagnete.de/eng/data_sheet_W-10-N.pdf) is a separate scenario. The [nine uniform sets](results/grade.json) at 9.9–10.1 mm and 1.29–1.32 T gave 36.43–39.58 mT, 1.551–1.685 MHz and 13.11–15.46 N at the centre interface. Including size tolerance widens the range relative to using the nominal dimension. Real lots and actual placement can go beyond it. The retail cubes have no established grade.
* The worksheet found a theoretical LC choice within 2.10% in 119,196 cases assuming measured component values, 5.7–6.8 µH and 25–75 pF stray. In a separate [small-signal receiver simulation](results/grade-reception.json), the selected positions for nine nominal-coil variants gave at most 1.36 dB loss relative to each setting's own peak. The firmware limits are 1.1–2.0 MHz. Neither test establishes a safe transmit voltage or a working tune in hardware.
* [Field errors](results/environment.json), [sorting](results/sorting.json) and [drift](results/drift.json) are separate sensitivities. The chosen thermal coefficients yield about −2.17 kHz per kelvin. The steel and magnet in an actual motor are unknown. Survey the fitted machine, stabilize temperature and repeat a stationary water test before rotated scans.
* The [radio estimate](radio.py) assumes a 16-turn solenoid, series loss and a first harmonic drive. The nominal RF voltage can reach approximately 34 V peak from a 5 V supply. Qualified measurements must check actual peaks, current, clipping and recovery. The [driver datasheet](https://www.ti.com/lit/ds/symlink/ucc27614.pdf) describes the output stage. Its high-side boost is transient. A constant resistance cannot capture that behaviour.
* [Signal pickup](results/pickup.json) is a limiting risk. The ideal fully recovered peak is only 0.574 µV per mL of water before resonant gain. A hypothetical aligned single-frequency plane wave of about 1.49 mV/m would induce a comparable voltage. Indoor electric fields and near-field coupling can behave differently. Record a quiet baseline, a connected blank and a matched empty tube.

## Two copper layers

| Check | Evidence and limits |
|---|---|
| Sources and positions | [KiCad readback](results/readback.json) compares component values, footprints, part codes and MPNs. [Placement audit](results/placement-audit.json) checks 470 console terminal features and 4 plate features against the catalogue and intended pads. Production origins and rotations still need a live fab preview. |
| Plotted copper | Independent reconnection of the [console Gerbers](../../mfg/console/verification/copper-audit.json) and [gradient Gerbers](../../mfg/gradient/verification/copper-audit.json) found zero opens, shorts or missing connected pads. The two intended winding ties have explicit treatment. Check the source digests before reusing a result. |
| Ground and return current | [Extracted tracks, vias and filled copper](results/return-paths.json) show 96.6% back ground area and 199 ground vias. No gap under the centreline of the front-side ADC bus, ADC clock and references, USB data, oscillator, flash, transmit logic and receiver signal groups. The resonator, power, motor and other routes do cross gaps. Projection alone cannot guarantee low noise. |
| USB | The [2D cross-section model](results/lines.json) estimates 91.1 Ω differential on the main run. Etch and material scenarios range from 80.5 to 99.5 Ω. This does not certify the complete channel, eye, connector or production stack. |
| Receive chain | [Passive checks](passive-tests.json), [amplifier tests](receiver-tests.json), [electrostatic extraction](results/electric.json) and [layout estimate](results/receiver-layout.json) use the saved schematic and [TI OPA356 model](https://www.ti.com/lit/zip/sbom848). Small-signal estimate near 1.53651 MHz is 69.8 dB across the amplifier stages. Including resonant enhancement, coil-to-ADC gain moved from 92.88 to 92.71 dB with estimated layout capacitances. Individual loop margins in the model exceed 80°. |
| Gradients | The [two series circuits](results/gradient-pulses.json) give 0.607 A transverse and 0.690 A axial estimates at steady state. Check actual winding resistance, direction, supply drop and pulse areas. The [independent sign test](results/axis-check.json) follows current through the plotted copper. |

The circuit reports record sources, exclusions and warnings. Omitted active devices, estimated loads, assumed supplies, leads and approximate parasitics limit the conclusions. Actual noise, driver stress, supply sag, receiver recovery, emissions and link operation require measurements. Do not select an assembly by simulation alone.

## What the synthetic images test

1. [Signed axes](results/axis-check.json) use a laboratory-frame spin rotation model, flux derivative, quantized waveforms and the host inverse. All eight test positions and motor senses peaked at the intended voxel across 7,840 synthetic frames. Omitting the I/Q sign conversion displaced the peaks. Confirm real cable order and motor direction separately.
2. [Firmware](results/firmware.json) rebuilt byte for byte with the recorded date. The C planner passed 1,008 valid and 19 invalid cases. The [digital loopback](results/loopback.json) exercised 14,104 simulated frames, 93,086,400 ADC bytes, the real C planner, framing, replay and reconstruction. There was no physical USB link, PIO or analog-to-digital conversion.
3. [Water timing](results/echo-timing.json) compares two echo delays against empty tubes. One imperfect pack cleared both checks in 600/600 trials, falling to 25/600 with twice the noise. An extremely flat field can give too broad a peak to assign a time. An ambiguous timing result needs investigation.
4. [Axial displacement](results/depth-study.json) compares two positions 10 mm apart and a return. A representative imperfect field gave 521/600 unflagged trials, 0/600 motionless controls and 55/600 at double noise. Median apparent shift was only 3.59 mm. This tests position sensitivity and sign. It cannot certify millimetre accuracy.
5. [Image study](results/echo-study.json) uses finite pulses, position-dependent fields, assumed relaxation, noise and the same host reconstruction. A 7 × 7 × 7 image grid has too little information for the fine detail in the social film. [Compare the ideal and sampled cases](../scan-lab.html). The 73.5 minute volume estimate excludes setup and transfer.

### Repeating checks

Use a working copy. Several scripts regenerate reports. Use the smaller [console installation](../console/README.md) for ordinary dry runs. The [analysis environment](requirements.txt) lists tested Python versions. The commands below run offline from the project root on Linux with Python 3.13, standard C and C++ compilers and the listed packages.

```sh
python -m unittest discover -s extra/console
python extra/engineering/check_cpl.py
python extra/engineering/axis_check.py
python extra/engineering/loopback.py
python extra/engineering/field_trials.py
python extra/engineering/grade.py
python extra/engineering/loaded_fit.py
```

The force and fit scripts use saved compliance matrices. To regenerate structural results, see [elasticity.py](elasticity.py) and [paired_frame.py](paired_frame.py). Other optional dependencies include PrusaSlicer 2.9.7, KiCad with the simulation setup, CUDA for [electric.py](electric.py), Noto Sans and Chromium for the drawings and Blender for the studio files. The [assembly viewer](../assembly-viewer.html) and scan viewer are self-contained.

### Related educational work

The [Martinos Center tabletop system](https://tabletop.martinos.org/index.php/Main_Page) illustrates a teaching instrument. [This rotating-sample demonstration](https://cds.ismrm.org/protected/14MProceedings/PDFfiles/4819.pdf#page=1) is relevant to obtaining different projections with a fixed gradient. See also [the low-field hardware paper](https://pubmed.ncbi.nlm.nih.gov/31765969/). These projects provide background. None tests this combination of parts.
