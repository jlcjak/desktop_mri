# Console U4 · comparison only

**Keep the assembly on hold.** The current order files still specify W25Q16JVSSIQ, code C131025. That is the only flash in the schematic, BOM, placement file and fabrication review. The information below is for evaluating availability. Do not mix it into the submitted parts list.

The [Winbond discontinuation notice](https://www.anglia.com/registration/pcn_ptn/docs/ptn/PTNW25Q16J280126.pdf#page=2) lists W25Q16RVCSJQ in the replacement column for the 208 mil package. The fab's live search returned no exact result for that MPN. The currently specified part had 36,321 in the [stock snapshot](../../mfg/parts-stock.csv). Existing inventory does not establish lifecycle support or a reservation.

## Fallback investigated on 21 December 2026

| Check | Current part | Unselected candidate |
|---|---|---|
| Part | [W25Q16JVSSIQ](https://www.digikey.com/en/products/detail/winbond-electronics/W25Q16JVSSIQ/6193769) | [W25Q64JVSSIQ](https://www.digikey.com/en/products/detail/winbond-electronics/W25Q64JVSSIQ/5803992) |
| Listing | Obsolete | Active at the time checked |
| Fab code | C131025 | C179171 |
| Capacity | 2 MiB | 8 MiB |
| Package | SOIC-8, 208 mil | SOIC-8, 208 mil |
| Fab stock | 36,321 | 31,958 |
| Pin order, 1 through 8 | CS, IO1, IO2, GND, IO0, CLK, IO3, VCC | Same in quad mode |
| Catalogue pads | 1.27 mm pitch | All eight numbers, coordinates and dimensions identical in catalogue data |

[Recorded pin and pad comparison](../engineering/results/flash-comparison.json). The candidate is listed at 2.7–3.6 V and would use the 3.3 V rail. Check the [Winbond datasheet](https://www.mouser.com/datasheet/2/949/w25q64jv_revj_03272018_plus-1489671.pdf) against the exact ordering suffix and current lot.

## Why this remains an engineering choice

The supplied firmware uses the Pico SDK's [Pico board defaults](https://github.com/raspberrypi/pico-sdk/blob/a1438dff1d38bd9c65dbd693f0e5db4b9ae91779/src/boards/include/boards/pico.h) and [Winbond boot stage](https://github.com/raspberrypi/pico-sdk/blob/a1438dff1d38bd9c65dbd693f0e5db4b9ae91779/src/rp2040/boot_stage2/boot2_w25q080.S). That stage explicitly describes support for W25Q16JV. It reads the quad-enable bit and uses the EBh read command, A0h mode value and four wait clocks. The candidate's catalogue footprint alone cannot verify these operations. The supplied build uses a 2 MiB address space.

An actual change would require approval, verification of power-on state and boot protocol, updated board records and a fresh overlay, fabrication review and firmware test. Verify repeated cold starts, loading, readback and USB enumeration on physical hardware. No trial assembly or substitute firmware was made.
