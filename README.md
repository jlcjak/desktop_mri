# Desktop MRI

Made with <a href="https://github.com/BackplaneWorks/Backplane"><img src="https://raw.githubusercontent.com/BackplaneWorks/Backplane/b25d653ed177773ffa354bd727b68f56671b9385/assets/icon/backplane-128.png" width="22" height="22" align="absmiddle" alt=""> <strong>Backplane</strong></a>

A tabletop magnetic resonance scanner for small samples. The design pairs a **36 mT permanent magnet** with a printed frame, a hand-wound RF coil and a USB console. One motor turns the specimen while the coils stay fixed.

[Quick start](#quick-start) · [Hardware](#hardware) · [1 mm study](#1-mm-study) · [How it works](#how-it-gets-depth) · [Build and safety](#before-any-build) · [File directory](#file-directory)

[![CAD render of the scanner on its plywood base, with the magnet stack on the left and USB console on the right](extra/media/machine.png)](extra/media/machine-and-parts.png)

**[Watch the 15-second concept film](extra/media/desktop-mri.mp4)** · [See the mechanism](extra/media/inside.mp4) · [Open the illustrated build guide](extra/build/build-guide.pdf) · [Download the project](https://github.com/jlcjak/desktop_mri/archive/refs/heads/main.zip)

> [!IMPORTANT]
> This prototype hasn’t been tested yet. Check [@jlcjak on X](https://x.com/jlcjak) for updates.

## Quick start

**Explore without hardware.** Download and extract the [project ZIP](https://github.com/jlcjak/desktop_mri/archive/refs/heads/main.zip). Open `START-HERE.html` in a browser to rotate the assembly and explore the baseline scans. Open `START-MM.html` for the newer imaging study. The HTML viewers run locally after extraction.

**Reconstruct a simulated tube.** From the project root, with a Python virtual environment active, run the following commands. No instrument is required.

```sh
cd extra/console
python -m pip install -r requirements.txt
python leaf.py preview tube --out simulated-tube
```

Open `simulated-tube/tube-sampled.png` to see the result. The [console guide](extra/console/README.md) explains how to change the noise model and try a leaf.

## Hardware

[![Parts arranged by assembly, including magnet trays, plywood base, frame ties, motor, coil and boards](extra/media/parts.png)](extra/media/parts.png)

The **15.8 mm sample channel** runs down the centre of the magnet trays. The first bench experiment uses a stationary tube of water. Moving the tube and returning it to its original position should shift the signal and bring it back again.

[![Console board on the left and the two faces of a gradient board on the right](extra/media/boards.png)](extra/media/boards.png)

Two PCB designs make up the electronics. The [console](boards/console/) handles timing, RF and USB. Two copies of the [gradient board](boards/gradient/) provide spatial encoding. Both designs use two copper layers.

[Mechanical CAD](mech/) · [Assembly STEP](mech/motorized_open.step) · [Print layouts](extra/print/) · [Board placement guide](extra/build/placement-guide.pdf) · [Firmware](extra/firmware/)

## 1 mm study

Can the scanner distinguish three liquid channels, each **1 mm wide**, separated by **1 mm walls**? The proposed test looks along the channels to collect signal through 8 mm of liquid. The two gaps should be visible, and removing one channel should change the reconstructed pattern.

[![Simulated stationary channel projection and a control with a missing tube](extra/millimeter/media/stationary.png)](extra/millimeter/media/guide.pdf)

The study keeps the same hardware and changes the pulse sequence and reconstruction. The stationary projection takes about 75 minutes in the model. The depth experiment takes about 7 hours 35 minutes. General 1 mm resolution remains unproven.

[![Simulated slices through three channels with a step in the centre channel](extra/millimeter/media/slices.png)](extra/millimeter/media/slices.mp4)

[Study overview](MILLIMETER.md) · [Illustrated guide](extra/millimeter/media/guide.pdf) · [Bench protocol](extra/millimeter/BENCH.md) · [Validation](extra/millimeter/VALIDATION.md) · [Study firmware](extra/millimeter/firmware/) · [Reconstruction code](extra/millimeter/host/)

## See what moves

[![Concept film showing the scanner, an organic specimen and an ideal simulated reconstruction](extra/media/desktop-mri.png)](extra/media/desktop-mri.mp4)

| View | What it shows |
|---|---|
| [15-second film](extra/media/desktop-mri.mp4) | A fixed side view, a fleshy leaf and a rotating **ideal** reconstruction. The film compresses the experiment. |
| [Cutaway](extra/media/inside.mp4) | The motor, shaft, coupling and specimen turn. The copper winding and printed coils stay still. |
| [Loading](extra/media/loading.mp4) | A visual guide to the manual loading motion. The parts in this view are undrilled blanks. The real parts need the [retaining pin and shims](extra/build/retention.pdf). |
| [Parts layout](extra/media/parts.png) · [Boards](extra/media/boards.png) | One plywood base, printed pieces, magnets shown in their trays, representative leads and fasteners, and three populated board models. |
| [Portable STEP](mech/motorized_open.step) · [Positions](extra/design/placements.json) | A fixed 147-item reference assembly. Use the offline viewer to rotate it, separate components and look inside. |

The leaf animation shows an ideal reconstruction. The [water tube](extra/media/simulation-tube.png), [leaf projection](extra/media/simulation-cross.png) and [coarse volume](extra/media/simulation-volume.png) use a separate model with imperfect magnets, finite pulses and assumed noise. Even these are predictions. The detailed film image uses much denser, noiseless samples.

## How it gets depth

A permanent magnet aligns some of the hydrogen nuclei in water. One coil transmits short radio pulses. The same coil then picks up a faint voltage as the nuclei come back into phase. The console records that voltage. Each reading mixes signals from the entire sensitive region.

A current pulse in the **T** winding gives different positions across the bore different phases. A **single motor** turns the specimen between views, so this one transverse pattern can encode multiple directions. The **A** winding changes phase along the bore. Without A, a transverse view integrates through depth. Varying A provides depth information without a second motor. Repetition and stable positioning are essential.

The sample channel is **15.8 mm across**. Allow room for the tube, closure, padding and retention. Start with the middle 14–16 mm of the channel length. The mechanical opening does not establish a uniform imaging volume.

| Experiment | Measurements | Minimum acquisition time |
|---|---|---:|
| Water profile | Seven transverse encodings, one angle | 1 min 41 s |
| Water position test | Seven axial encodings at each of three placements | 8 min 24 s |
| Tube side view | 9 × 9 encodings, one angle | 12 min 58 s |
| Leaf projection | 12 angles, nine transverse encodings | 13 min 30 s |
| Leaf volume | 10 angles, 7 × 7 encodings, 7 × 7 × 7 output grid | 73 min 30 s |

Times exclude setup, positioning, USB transfers and checks. Grid spacing alone cannot establish resolution. The [scan viewer](extra/scan-lab.html) and [assembly viewer](extra/assembly-viewer.html) run locally in a modern browser after extraction. The assembly uses WebGL 2.

## Before any build

**Inanimate samples only.** Keep the magnets packed during the empty fit tests. Strong magnets can accelerate loose objects, trap fingers and shatter. The field persists with both cables unplugged. Keep away from implanted and body-worn medical devices. Use an experienced builder, a restrained fixture and a protective barrier. Read [magnet handling precautions](https://www.supermagnete.de/eng/safety-neodymium), [static field risks](https://www.fda.gov/radiation-emitting-products/mri-magnetic-resonance-imaging/benefits-and-risks) and page 2 of the bench guide.

The RF circuit can develop tens of volts from the 5 V supply. The terminal guard has no interlock. Never reach in, open a guard or adjust the sample or tuning while connected. Remove **both** USB and DC power and verify discharge. First power, RF containment and probe checks require qualified supervision.

## File directory

| Task | Use these files |
|---|---|
| Check supply and costs | [Sourcing notes](extra/build/order-notes.pdf), [retail parts list](extra/sourcing/retail.csv), [local and express candidates](extra/sourcing/alternatives.csv), [electronics stock](mfg/parts-stock.csv) |
| Inspect the design | [engineering evidence](extra/engineering/README.md), [assembly dimensions](extra/design/dimensions.json) |
| Test printer fit | [First bed](extra/print/01-gauges.3mf), [print queue](extra/build/print-queue.pdf), [14 grouped layouts](extra/print/) or [18 individual STL files](mfg/print/). Choose one route. |
| Assemble | [Bench guide](extra/build/build-guide.pdf), [plywood template](extra/build/base-template.pdf), [pole maps](extra/build/pole-template.pdf), [signed field check](extra/build/field-check.pdf), [insert lock](extra/build/retention.pdf). Print templates at 100% and check the scale bars. |
| Review both boards | [Console](boards/console/console.kicad_pro), [plate](boards/gradient/gradient.kicad_pro), [component orientation guide](extra/build/placement-guide.pdf), [console outputs](mfg/console/) and [plate outputs](mfg/gradient/) |
| Try a dry run | [USB console and offline examples](extra/console/README.md), [firmware source](extra/firmware/), [firmware image](extra/console/leaf.uf2), [water test](extra/build/echo-test.pdf) |

### Two differences between the model and the shop build

* The STEP has four 200 mm ties. Use the longer M4 brass stock, cut and deburred to **205 mm**. This changes only how far each end sticks out. Check all four corners with the actual washers and nuts.
* The insert, barrel and cap are supplied as blanks. Shim and match-drill them together on the bench, off the machine. Fit the removable PETG pin and securing band before rotation. The motor stays unplugged until retention is proven.

### Design checks

Review the [engineering notes](extra/engineering/README.md), [flash part comparison](extra/sourcing/flash.md) and [leaf simulations](extra/leaf-scan/README.md) before selecting components. Magnet grade and alignment, RF tuning, noise and sample retention all need physical verification.

[Back to top](#desktop-mri)
