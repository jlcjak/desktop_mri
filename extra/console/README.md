# Running the desktop scanner console

Start offline. The included examples require no instrument and the examples below never open a serial port. These instructions assume a terminal in this folder and a recent Python 3 virtual environment. The build was tested with Python 3.13.

```sh
python -m pip install -r requirements.txt
python -m unittest discover
python leaf.py preview tube --out simulated-tube
python leaf.py plan --preset profile
```

Open `simulated-tube/tube-sampled.png`. For a simulated leaf try `python leaf.py preview volume --out simulated-leaf`. Use a new output directory for each run. Input files are under [virtual](../engineering/results/virtual/). The [interactive viewer](../scan-lab.html) also works without Python.

| Preview option | Input |
|---|---|
| `--model linear` | Linear phase encoding without imperfections or noise |
| `--model nominal` | Nominal magnets and physical coil model with finite pulses |
| `--model pack` | One imperfect magnet set, small positioning errors and a frequency offset |
| `--model sampled` | The preceding case with modelled noise, the default |

Use `python leaf.py presets` for all ten experiments and their lower time bounds. The quick presets sacrifice considerable signal. `plan` checks the gradient lengths, angle count and repetition settings offline. For example, `python leaf.py plan --preset volume` reports 5,880 shots. Plan and preview commands cannot confirm that a pulse or sample is safe.

## Real data

Work through the [bench guide](../build/build-guide.pdf) in order. Qualified help is required for magnet handling and first power and RF tests. Both the DC supply and USB must be removed and discharge checked before any manual adjustment. Only inanimate, secured samples. No automatic port selection. The software flag `--covered` records an operator's assertion. There is no cover sensor, no position sensor and no independent hardware interlock.

| Stage | Command or control | Check before continuing |
|---|---|---|
| Dry fit | Copy [ties.csv](ties.csv) and run `python check_ties.py measured-ties.csv` | Full engagement and at least one clean thread beyond every nut. Check alignment and motion separately. |
| Pole sorting | Copy [cubes.csv](cubes.csv) and run `python sort_cubes.py measured-cubes.csv` | Signed, repeatable measurements at the same standoff. Match slot numbers with the [pole sheets](../build/pole-template.pdf). |
| Tray orientation | [Field worksheet](../build/field-check.pdf) and `python check_field.py` with four isolated readings and the assembled value in mT | Compare positive X in the cap view with the fixture restrained. A flipped tray can fit on the rods. Check individual poles separately. |
| Load firmware | See page 14 for the [UF2 file](leaf.uf2), SW1 and SW2 | Confirm rails and USB enumeration under supervised current-limited conditions. |
| Read status | `python leaf.py ports`, then `python leaf.py --port PORT status` | Replace PORT with the actual USB CDC device. The RP2040 should report 132 MHz, 22 MS/s and disarmed. |
| Check baseline | See pp. 14–15 for `noise` and `baseline.py` | Compare the silent receiver with and without the external adapter. Resolve clipping, high bias, oscillations and narrow peaks. |
| Tune | `python trim.py --mt 36.087` is an offline example | Use the measured field. The power detector indicates relative burst amplitude. An LC peak alone tells you nothing about water. |
| Prove the echo | Follow p. 16 and [echo-test.pdf](../build/echo-test.pdf) | Compare water and an empty tube at two pulse delays. The test stops on warnings. Repeat independently. |
| Prove depth | See p. 17 for A, B and A2 and `check_depth.py` | Translate the same tube 10 mm toward the cap and back at one angle. Check the sign and return. This tests sensitivity to position. |
| Test rotation separately | Use the short `index` before the `tour` on p. 14 | Watch the barrel. Measure travel, repeatability and direction. The step counter reports commands. Keep the motor disconnected until retention and unpowered motion are verified. |
| Scan | Page 18, first `profile`, then `tube` | Both use one angle. For later rotated scans set measured `--steps` and `--direction`. Optional `--track` needs four or more pairs per point and a reliable central echo. |

The examples on pp. 15–18 use F and P for **measured** frequency in hertz and calibrated first-pulse width in microseconds. The refocusing pulse is twice as long. Never take the predicted 41 µs or the simulated frequency as a verified setting. No automatic power-up scan exists. Stop on abnormal current, temperature, movement, clipping or power loss. A short in-progress command can finish after a host abort.

## Inspect a capture

Keep every file in the original run folder. Use a second disk for a backup. From this directory use `python verify_capture.py RUN` to check a scan. The verifier checks the USB record sequence, saved payload checksums, waveform lengths, timing, I/Q fits, gradient order, references and reconstructed samples. It can identify an incomplete scan. It cannot certify that a signal is magnetic resonance.

* `run.json` holds arguments and device status. `frames.csv` indexes each 8-bit waveform in `traces.u8`. The two phase steps are saved individually.
* `shots.npz` contains the averaged spatial samples, common-mode estimates and repeat variation. Raw I/Q uses positive frequency so that increasing frequency gives increasing phase. Spatial samples use the complex conjugate once for the negative Fourier exponent. The `phase_convention` field identifies this choice. Keep the original voltage records for any later sign checks.
* `reference.csv` records central echo checks where applicable. When enabled, bounded frequency tracking adjusts later views only. It cannot correct miswired gradients or a strongly nonuniform magnet.
* `reconstruction.npz` stores the complex volume in Z, Y, X order. To try another taper run `python leaf.py reconstruct RUN/shots.npz --window 0.6 --out different-window`. Use a new name. The PNG is for viewing.

Facing the cap, +X points right, +Y points up and +Z points toward you. Positive rotation is counterclockwise in this view. The first view starts after any take-up. A single angle recovers a transverse profile or a side projection, with one unobserved direction integrated. The reconstruction grid is not a measurement of resolution.

## Rebuild the firmware

The [source](../firmware/) targets an RP2040 with a 12 MHz crystal and 2 MiB W25Q16JV flash. The build uses the Pico SDK 2.2.0 with TinyUSB, a native C compiler, Arm GNU Embedded toolchain, CMake, Ninja, Bash and Python 3. Set `PICO_SDK_PATH` to your SDK. Run `bash ../firmware/build.sh` here in a working copy. It regenerates `leaf.uf2` and runs sequence, PIO and firmware-image checks. No upload occurs.

For a byte-for-byte comparison, start in a clean build directory. Use [the recorded SDK, TinyUSB and toolchain](../engineering/results/firmware.json) and set `export SOURCE_DATE_EPOCH=1797724800` before the build. The SDK places the build date in the binary. The verified image has SHA-256 `9140b480042d794e3c54678a2dcef38190b9207501a322ddc032ffd7fd8ade91`.

The USB firmware accepts finite operations and uses a watchdog, an arm timeout, a DC presence input, minimum repetition time and bounds on every pulse. The ADC runs through the two RF pulses. The console keeps the selected window only. `echo` preserves up to 600 µs on either side of the expected centre. Normal imaging uses 120 µs before and 180 µs after. FID and detector commands include the transmit transient. Treat it as a diagnostic only.

