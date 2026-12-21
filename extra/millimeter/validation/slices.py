"""Alternate 3D scan. Keep the transverse frequencies. Use fewer axial
encodings to measure each one more often. All data are synthetic.
"""

import argparse
import json
from dataclasses import asdict, replace
import numpy as np
from mm_study import (
    OUT,
    PLANS,
    Conditions,
    calibrate,
    capillaries,
    echo,
    save_json,
    run,
    metrics,
    example,
    target,
)
from depth import stepped, test as depth_test
from repeat import series
from profiles import scale


def choose(lab, c, cuda):
    # The 7-19 sample axial sweep is exploratory and separate from the
    # final evaluation. Do not select any thresholds from this sweep.
    output = {}
    for nz, n in [(7, 20), (9, 16), (11, 12), (13, 10), (15, 10), (17, 8), (19, 8)]:
        p = replace(PLANS["volume"], nz=nz, pairs=n, ref=110)
        samples = {}
        for kind in ["x", "gap", "y", "step", "tilted"]:
            sample = stepped() if kind == "step" else capillaries(length=8.0, **target(kind))
            a, sd = run(lab, sample, p, c, cuda=cuda)
            ans = series(a, sd, p, c, kind if kind != "step" else "x", seed=72674, n=128)
            if kind == "step":
                ans["depth"] = depth_test(a, sd, p, c, seed=8366, n=128)
            samples[kind] = ans
        output[str(nz)] = dict(plan=asdict(p), metrics=metrics(p, c), cases=samples)
        print("explore", nz, n, flush=True)
    save_json(
        OUT / "slice-options.json",
        dict(
            origin="simulated",
            cases=output,
            decision="11 encodings keep the modelled axial response below 2 mm with strong channel and depth contrast. Retain the 18 existing angles and increase reference pairs to 144 for a margin. Final evaluation uses different random numbers.",
        ),
    )


# Repeat with one geometry, one phantom family and an independent noise seed.
def study(lab, c, cuda):
    p = PLANS["slices"]
    cases = {}
    for kind in [
        "x",
        "y",
        "z",
        "tilted",
        "oblique",
        "gap",
        "filled",
        "one",
        "step",
        "step-reversed",
    ]:
        is_step = kind.startswith("step")
        direction = "x" if is_step else kind
        sample = (
            stepped(kind == "step-reversed") if is_step else capillaries(length=8.0, **target(kind))
        )
        a, sd = run(lab, sample, p, c, cuda=cuda)
        k, x, y, ex = example(a, sd, p, c, direction, seed=626)
        h = dict(
            origin="simulated",
            case="slices-" + kind,
            plan=asdict(p),
            cal=asdict(c),
            metrics=metrics(p, c),
            object=kind,
            conditions=asdict(Conditions()),
            example=ex,
            noise_mV=scale(p) * sd,
            sigma_single_echo_mV=sd,
        )
        h["split"] = series(a, sd, p, c, direction, seed=824697, n=256)
        if kind in ("x", "y", "gap", "step", "step-reversed"):
            h["depth"] = depth_test(a, sd, p, c, seed=476911, n=256)
            h["noise_1p5"] = series(a, sd * 1.5, p, c, direction, seed=506297, n=256)
            h["noise_2"] = series(a, sd * 2, p, c, direction, seed=285829, n=256)
        print(
            kind,
            h["split"]["full"],
            h["split"]["all_with_reference_approx"],
            h.get("depth", {}).get("forward"),
            h.get("depth", {}).get("reversed"),
            flush=True,
        )
        np.savez_compressed(
            OUT / ("slices-" + kind + ".npz"),
            metadata=json.dumps(h),
            kspace=k,
            signals_mV=a.astype("F"),
            distance=x,
            profile=y,
        )
        cases[kind] = h
    result = dict(
        origin="simulated",
        method=__doc__,
        conditions="Same signed peak rule as the fine volume scan. Noise seeds separate from the preset search. A check on one known row only. Angles, magnet pack and field assumptions unchanged. Full plus interleaved subsets on independent read noise. Phase reference amplitude screen approximate. Depth check separate.",
        cases=cases,
        stress={},
    )
    for key, env in [
        ("slip", Conditions(motor_error=3.0, roll_deg=4.0)),
        ("tilt of field amplitude", Conditions(b1=0.9)),
        ("weak", Conditions(rf_scale=0.67)),
        ("warm", Conditions(carrier_error=-1600.0)),
        (
            "combined",
            Conditions(
                tscale=0.96,
                b1=0.89,
                motor_error=2.0,
                y_mm=-0.05,
                carrier_error=900.0,
                rf_scale=0.80,
            ),
        ),
    ]:
        a, sd = run(lab, stepped(), p, c, env, cuda)
        mult = {"weak": 1.25, "combined": 1.5}.get(key, 1.0)
        s = series(a, sd * mult, p, c, "x", seed=824697, n=256)
        d = depth_test(a, sd * mult, p, c, seed=476911, n=256)
        result["stress"][key] = dict(input=asdict(env), noise_scale=mult, split=s, depth=d)
        print(key, s["all_with_reference_approx"], d["forward"], flush=True)
    save_json(OUT / "slices.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    parser.add_argument(
        "--explore", action="store_true", help="Also regenerate the exploratory sweep"
    )
    args = parser.parse_args()
    lab = echo.Laboratory()
    c, _ = calibrate(lab, args.cuda)
    study(lab, c, args.cuda)
    if args.explore:
        choose(lab, c, args.cuda)
