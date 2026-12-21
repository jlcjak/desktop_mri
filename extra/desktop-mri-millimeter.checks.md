# Verification after extraction · 21 December 2026

**Hold the order.** These checks cover files, code and simulated data. The scanner has no measured images. Read the [bench protocol](millimeter/BENCH.md) and [manufacturing review](../.backplane/review.md) before considering hardware.

| Local package | Files verified against its manifest | SHA-256 of the entire ZIP |
|---|---:|---|
| [Saved original](archive/desktop-mri-36mt-20261221.zip) | 581 | `624b000c10fddd2c40bf9ede54bf26e06a7fe760fc51f0d67aea5378b705d4bd` |
| [1 mm study](desktop-mri-millimeter.zip) | 675 | `2c7570d18a67d2c7eab26e4808a666a383acabd1b985c0216e06cf62d5e1088f` |

The original includes saved files only. The mechanical editor's unsaved state remains separate. All 675 files listed in the new manifest matched the project at handoff. The PCB, manufacturing, mechanical design and original guide files matched the saved baseline, excluding the editor lock.

## Checks on a fresh extraction of the new package

- Both release checkers and all 26 unit tests passed.
- The browser viewer tested 56 scan and plane combinations at six window widths. Maximum absolute difference from a direct double-precision Fourier sum was below 0.00000001 mV. No network requests were required.
- The host exported one simulated projection and one simulated 3D scan. The numerical arrays were finite and had their expected dimensions.
- The sample alignment sheet, guide, load calculations, viewer and RP2040 firmware were regenerated. A fresh package built in this environment matched the distributed ZIP byte for byte.
- In a separate empty Python 3.13 environment, only the documented host requirements and their dependencies were installed. A volume plan and a simulated end-view projection ran successfully.

Open [the overview](../START-MM.html) or the [detailed verification record](millimeter/output/verification.json). The [model assumptions](millimeter/VALIDATION.md) explain why simulated feature separation cannot certify absolute accuracy or real hardware performance.
