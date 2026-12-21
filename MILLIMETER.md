# Desktop MRI · 1 mm edition

**Order on hold. No physical image yet.** The new firmware and scan software target three 1 mm liquid channels on 2 mm centres. This is a simulated design study of one made-to-measure object, with a plan for testing actual feature size.

**[Start here](START-MM.html) · [Read the 11-page guide](extra/millimeter/media/guide.pdf) · [Explore the scans](extra/millimeter/VIEW.html) · [Bench protocol](extra/millimeter/BENCH.md) · [Validation](extra/millimeter/VALIDATION.md)**

[![Simulated depth scan with a 3 mm step in the centre tube](extra/millimeter/media/slices.png)](extra/millimeter/media/slices.mp4)

The [new version](extra/millimeter/README.md) keeps both two-layer PCB designs, the motor, coil and magnetic frame. It adds a 24-echo pulse train, new software and a measured test insert. Start with the stationary 75-minute projection. A second mode resolves depth with thicker slices in about 7 h 35 min. The modeled ideal response in that scan is about 0.94 mm across and 1.82 mm along the bore. There is no claim of general 1 mm accuracy.

The [original design](README.md) is included for the shared hardware. Use [millimeter.uf2](extra/millimeter/host/millimeter.uf2) with [mm.py](extra/millimeter/host/mm.py) for the new host. The [original image](extra/console/leaf.uf2) is retained. The [manufacturing review](.backplane/review.md) still applies. Never operate an energized prototype unattended.

The separate original archive is named `desktop-mri-36mt-20261221.zip`, from local tag `desktop-mri-36mt-baseline-20261221` at `6054866998ce1f0f488994754f040ee3b5e04413`. Its SHA-256 is `624b000c10fddd2c40bf9ede54bf26e06a7fe760fc51f0d67aea5378b705d4bd`. It preserves saved files only. The new package includes the original manufacturing set without nesting a second copy of the old ZIP.

From the extracted root use `python3 extra/millimeter/validation/release_mm.py` to check the package offline. On systems with GNU coreutils, `sha256sum --quiet -c SHA256SUMS` also verifies every file listed in its manifest.

