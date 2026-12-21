"""Dimensional screens for nonconductive, fully contained specimen packs.
Repeat the image test at plausible tube tolerances and new indexed stop angles.
"""

import numpy as np
from unittest.mock import patch
from mm_study import (
    Conditions,
    OUT,
    PLANS,
    argparse,
    calibrate,
    capillaries,
    echo,
    example,
    json,
    run,
    save_json,
    scale,
)
from repeat import series
from forward import rotation
from depth import stack
import math


def dimensions():
    cad = json.loads((OUT.parents[1] / "design/dimensions.json").read_text())
    bore = cad["caddy"]["bore"]
    env = {
        "triplet": (13.2, 6.2, 13.2),
        "pattern": (11.8, 9.0, 9.0),
        "stepped": (7.5, 4.0, 16.8),
        "calibration": (11.8, 8.4, 8.4),
    }
    out = {}
    for key, (a, b, c) in env.items():
        diag = math.hypot(a, b)
        assert diag < bore
        out[key] = dict(
            maximum_pack_XYZ_mm=[a, b, c],
            diagonal_mm=diag,
            nominal_radial_room_mm=(bore - diag) / 2,
            if_diameter_0p4_small_mm=(bore - 0.4 - diag) / 2,
        )
    return dict(
        model=cad["caddy"],
        limit="Completed outer envelope includes all seams, labels, caps and both barriers. FDM bore ovality, debris and the actual joint could remove all clearance. Verify on the printed parts. Use compliant restraint, never an interference fit to hold liquid.",
        packages=out,
    )


def at_stops(name, c, p, lab, cuda):
    a = json.loads((OUT / "indexing.json").read_text())["modes"][name]
    pos = p.pulses(c)[2]
    h = np.array(a["poses"])
    assert np.array_equal(h[:, 0], pos[1:])
    a0 = 2 * np.pi * pos / c.steps
    true = a0 + np.radians(np.r_[0.0, h[:, 3]])
    before = rotation(pos, p, c, Conditions())
    s = capillaries(length=8.0)
    with patch("forward.rotation", return_value=true):
        v, sd = run(lab, s, p, c, cuda=cuda)
    baseline = np.load(OUT / (name + "-x.npz"))["signals_mV"].astype("D")
    compare = np.max(abs(example(v, sd, p, c, "x")[2] - example(baseline, sd, p, c, "x")[2])) / (
        sd * scale(p)
    )
    return dict(
        nominal_insert_deg=np.degrees(true).tolist(),
        largest_change_from_interpolated_angle_deg=float(np.max(abs(np.degrees(true - before)))),
        maximum_profile_change_in_noise_units=float(compare),
        line=series(v, sd, p, c, "x", seed=7921, n=128),
    )


def tubing(name, c, p, lab, cuda):
    out = {}
    for desc, ids, ods in [
        ("nominal", [1.0] * 3, [2.0] * 3),
        ("small", [0.9] * 3, [1.9] * 3),
        ("large", [1.1] * 3, [2.1] * 3),
        ("small_middle", [1.1, 0.9, 1.1], [1.9, 1.9, 1.9]),
        ("thin_walls", [1.1] * 3, [1.9] * 3),
        ("small_outer", [0.9, 1.1, 0.9], [2.1, 2.1, 2.1]),
    ]:
        centres = [-(ods[0] + ods[1]) / 2, 0.0, (ods[1] + ods[2]) / 2]
        obj = stack(
            [
                capillaries(
                    [x],
                    diameter=t,
                    length=8.0,
                    axis="x" if p.angles == 1 else "z",
                    roll=90 if p.angles == 1 else 0,
                )
                for t, x in zip(ids, centres)
            ]
        )
        s, sd = run(lab, obj, p, c, cuda=cuda)
        result = series(s, sd, p, c, "z" if p.angles == 1 else "x", seed=955028, n=128)
        out[desc] = dict(ID_mm=ids, OD_mm=ods, centres_mm=centres, line=result)
        print(name, desc, result["full"], result["all_with_reference_approx"], flush=True)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    cuda = parser.parse_args().cuda
    lab = echo.Laboratory()
    c, _ = calibrate(lab, cuda)
    o = dict(
        method=__doc__,
        conditions="True commanded stop list with one nominal load and grip, measured gearbox assumed, moving tests compare to legacy interpolation. Tube cases test the nominal ±2 mm centre criterion unchanged, without redetermining the threshold. Tube dimensions are examples, not measured.",
        dimensions=dimensions(),
        indexed={},
        tubing={},
    )
    for name in ["detail", "end", "volume", "deep"]:
        if name in ("end", "volume"):
            o["indexed"][name] = at_stops(name, c, PLANS[name], lab, cuda)
        o["tubing"][name] = tubing(name, c, PLANS[name], lab, cuda)
    save_json(OUT / "assembly.json", o)
