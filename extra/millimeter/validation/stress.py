"""Sensitivity tests with deliberately imperfect, unmeasured hardware.
These are scenarios rather than a statistical model of a supplier or our success rate.
"""

import numpy as np
from mm_study import (
    PLANS,
    OUT,
    capillaries,
    Conditions,
    run,
    echo,
    calibrate,
    trials,
    asdict,
    save_json,
)
from forward import fill_lattice, perturbations
from magnet import series, probes
import argparse


def score(lab, name, c, cuda, env, sdmult=1.0, length=8.0, kind=None):
    p = PLANS[name]
    if kind is None:
        kind = "z" if p.angles == 1 else "x"
    obj = capillaries(
        axis="x" if kind == "z" else "z", roll=90 if kind == "z" else 0, length=length
    )
    a, sd = run(lab, obj, p, c, env, cuda)
    result = trials(a, sd * sdmult, p, c, kind, n=96, seed=71345)
    result["input"] = asdict(env)
    result["noise_scale"] = sdmult
    result["liquid_length_mm"] = length
    return result


def magnets(lab, cuda):
    span = np.array([np.ptp(x) for x in series(probes(8, 8))][1:])
    order = np.argsort(span)
    packs = list(perturbations())
    out = []
    for rank in [0, 8, 22, 44, 74, 104, 135, 164, 195, 225, 255, 277, 291, 299]:
        i = int(order[rank])
        pack = fill_lattice(lab, packs[i])
        record = dict(rank=rank, pack=i, spread_Hz=float(span[i]), centre_Hz=float(pack.centres[1]))
        try:
            cal, check = calibrate(pack, cuda)
            record.update(calibration=check)
            for name in ("detail", "volume"):
                record[name] = score(pack, name, cal, cuda, Conditions())
        except ValueError as ex:
            record["stopped"] = str(ex)
        out.append(record)
        print(
            rank,
            round(span[i]),
            *[record.get(n, {}).get("pass_and_reference") for n in ("detail", "volume")],
            flush=True,
        )
    return out


def factors(lab, c, cuda):
    out = {}
    for title, env, nm, length in [
        ("nominal", Conditions(), 1.0, 8.0),
        ("small tip", Conditions(b1=0.90), 1.0, 8.0),
        ("large tip", Conditions(b1=1.1), 1.0, 8.0),
        ("slides 0.3 mm", Conditions(y_mm=0.04, z_mm=-0.15), 1.0, 8.0),
        ("gradient scale", Conditions(tscale=0.94, ascale=0.94), 1.0, 8.0),
        ("weak receiver", Conditions(rf_scale=0.67), 1.25, 8.0),
        ("rotor error", Conditions(motor_error=3.0, roll_deg=4.0), 1.0, 8.0),
        ("short", Conditions(), 1.0, 6.0),
        ("extra 150 ms", Conditions(tr_offset=150000), 1.0, 8.0),
        ("extra 1 ms", Conditions(tr_offset=1000), 1.0, 8.0),
        ("extra 0.16 us", Conditions(tr_offset=0.16), 1.0, 8.0),
        ("residual removed", Conditions(residual=False), 1.0, 8.0),
        ("hot", Conditions(carrier_error=-1600), 1.0, 8.0),
        (
            "several",
            Conditions(
                b1=0.89, tscale=0.96, motor_error=2.0, y_mm=-0.05, carrier_error=900, rf_scale=0.80
            ),
            1.5,
            8.0,
        ),
    ]:
        out[title] = {
            name: score(lab, name, c, cuda, env, nm, length) for name in ("detail", "volume")
        }
        print(title, *[t["pass_and_reference"] for t in out[title].values()], flush=True)
    return out


def drift(lab, c, cuda):
    """Approximate drift by stitching contiguous blocks from steady offset runs.
    This omits transients crossing the block boundaries. Track no signal from outside.
    """
    out = {}
    for name in ("detail", "volume"):
        p = PLANS[name]
        obj = capillaries(
            axis="x" if p.angles == 1 else "z", roll=90 if p.angles == 1 else 0, length=8.0
        )
        raw = []
        for i in range(13):
            offset = 155.0 - 2166.0 * i * 0.125
            a, sd = run(lab, obj, p, c, Conditions(carrier_error=offset), cuda)
            raw.append(a)
        a = np.array(raw).reshape(13, -1, p.echoes)
        summary = []
        for idx in [0, 1, 2, 4, 8, 12]:
            it = np.rint(np.linspace(0, idx, a.shape[1])).astype(int)
            v = a[it, np.arange(len(it))].reshape(raw[0].shape)
            result = trials(v, sd, p, c, "z" if p.angles == 1 else "x", n=128, seed=44497)
            from combine import references

            refs = references(v, p)
            summary.append(
                dict(
                    change_K=idx * 0.125,
                    final_Hz=155.0 - 2166.0 * idx * 0.125,
                    max_reference_change_rad=float(
                        abs(np.angle(refs[:, 0] * refs[:, 1].conj())).max()
                    ),
                    **result,
                )
            )
        out[name] = summary
        print("drift", name, [x["pass_and_reference"] for x in summary], flush=True)
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--cuda", action="store_true")
    arg = a.parse_args()
    lab = echo.Laboratory()
    c, _ = calibrate(lab, arg.cuda)
    fs = factors(lab, c, arg.cuda)
    save_json(OUT / "sensitivity.json", fs)
    packs = magnets(lab, arg.cuda)
    save_json(OUT / "magnet-lots.json", packs)
    thermal = drift(lab, c, arg.cuda)
    save_json(OUT / "thermal.json", thermal)
