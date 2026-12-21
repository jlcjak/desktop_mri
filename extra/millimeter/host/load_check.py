"""First-order, offline comparison of measured upper bounds with nameplates.
The input must include tolerances and probe errors, not typical readings.
This is never an instruction to apply power or to attach probes.
"""

import json
import argparse
import math
from pathlib import Path

KEYS = (
    "V5_upper",
    "driver_V5_lower",
    "T_path_ohm_lower",
    "A_path_ohm_lower",
    "T_A_upper",
    "A_A_upper",
    "RF_A_rms_during_upper",
    "tank_V_rms_during_upper",
    "tank_abs_V_peak_upper",
    "DC_A_upper",
    "board_max_C",
)


def screen(values):
    if set(values) != set(KEYS):
        raise ValueError("Provide exactly " + ", ".join(KEYS))
    if not all(type(v) in (float, int) and math.isfinite(v) and v > 0 for v in values.values()):
        raise ValueError("Enter measured positive bounds. Include uncertainty.")
    b = values
    if (
        b["driver_V5_lower"] > b["V5_upper"]
        or b["tank_abs_V_peak_upper"] < b["tank_V_rms_during_upper"]
    ):
        raise ValueError("Inconsistent voltage bounds")
    it = max(b["T_A_upper"], b["V5_upper"] / b["T_path_ohm_lower"])
    ia = max(b["A_A_upper"], b["V5_upper"] / b["A_path_ohm_lower"])
    # Allow worst positive tolerance on a dissipating series part.
    # Limit pair uses a conservative upper current with both at -1%.
    rf = b["RF_A_rms_during_upper"]
    lim = b["tank_V_rms_during_upper"] / (2 * 990.0)
    p = dict(
        R17=2.31 * rf**2,
        R51=2.31 * it**2,
        R54=3.333 * ia**2,
        R22=1010.0 * lim**2,
        R23=1010.0 * lim**2,
    )
    limits = dict(R17=1.0, R51=1.0, R54=2.0, R22=0.25, R23=0.25)
    flags = [
        k + " above continuous nameplate during a pulse" for k, v in p.items() if v >= limits[k]
    ]
    if b["board_max_C"] >= 70:
        flags.append("component derating and thermal review required")
    if b["V5_upper"] > 5.25 or b["driver_V5_lower"] < 4.5:
        flags.append("rail outside design range")
    if b["tank_abs_V_peak_upper"] >= 100.0:
        flags.append("tank exceeds rated capacitor voltage")
    if max(b["DC_A_upper"], it + ia) >= 2.0:
        flags.append("nominal hold current of F1 reached or exceeded")
    return dict(
        conservative_W_during_burst=p,
        continuous_W=limits,
        current_upper_A={"T": it, "A": ia},
        flags=flags,
        release=False,
        scope="Only a screening calculation. Values below absolute ratings do not prove safety. Review derating, pulse ratings, reverse output, capacitor AC stress, hot spots, EMI, interlocks and abnormal operation separately.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?", help="omit to print a blank worksheet")
    a = parser.parse_args()
    if not a.path:
        print(json.dumps(dict.fromkeys(KEYS), indent=2))
        return 0
    check = screen(json.loads(a.path.read_text()))
    print(json.dumps(check, indent=2))
    return 2 if check["flags"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
