"""Finite-pulse digital experiments for mm-2. No access to USB or the scanner."""

from __future__ import annotations
from dataclasses import replace as replace, asdict
import argparse
import time
import json
from pathlib import Path as Path
import numpy as np
from forward import capillaries, Conditions, run, noise, echo, OUT
from encoding import Plan as Plan, PLANS, Cal, linear, polarities
from profiles import scale, width, evaluate, judge
from combine import echo_weights, assemble, reorder
from calibrate import fit, centre
from session import save_json

POSITIONS = [(0, 0), (-2.2, 0), (2.2, 0), (0, -2.2), (0, 2.2), (1.6, -1.6)]
DRAWS = 256
NOISE_SEED = 626


def calibrate(lab, cuda, env=Conditions()):
    p = PLANS["cal"]
    found = []
    scores = []
    for i, (y, z) in enumerate(POSITIONS):
        s = capillaries([0], length=8.0, diameter=2.0, shift=(0, y, z), axis="x")
        a, sd = run(lab, s, p, Cal(), env, cuda)
        xy, r = centre(assemble(noise(a, sd, p, 521 + i), p, Cal()), p, Cal())
        found.append(xy)
        scores.append(r)
    c, evidence = fit(POSITIONS, found)
    return c, dict(
        origin="simulated",
        cal=asdict(c),
        scores=scores,
        check=evidence,
        description="Five translated 2 mm bores for the fit and a sixth independent placement. Same hardware model. No position measurement errors. Noise seeds 521 through 526.",
    )


def target(kind):
    """Fixed test looks along X. Turn the same sample 90 degrees about Y for the motor run."""
    return dict(
        x=dict(axis="z", roll=0),
        y=dict(axis="z", roll=90),
        z=dict(axis="x", roll=90),
        oblique=dict(axis="z", roll=31, shift=(0.23, -0.33, 0.4)),
        tilted=dict(axis="z", roll=31, tilt=6, shift=(0.23, -0.33, 0.4)),
        transverse=dict(axis="x", roll=0),
        water=dict(axis="z", roll=0, material="water"),
        fixed_plant=dict(axis="x", roll=90, material=(0.9, 0.8, 0.055)),
        fixed_water_gap=dict(axis="x", roll=90, material="water", centres=[-2.0, 2.0]),
        fixed_water=dict(axis="x", roll=90, material="water"),
        fixed_shift=dict(axis="x", roll=83, shift=(0.3, -0.24, 0.27)),
        fixed_gap=dict(axis="x", roll=90, centres=[-2.0, 2.0]),
        gap=dict(axis="z", roll=0, centres=[-2.0, 2.0]),
        filled=dict(axis="z", roll=0, centres=[0.0], diameter=4.8),
        fixed_filled=dict(axis="x", roll=90, centres=[0.0], diameter=4.8),
        fixed_one=dict(axis="x", roll=90, centres=[0.0]),
        one=dict(axis="z", roll=0, centres=[0.0]),
    )[kind]


def line(kind, p):
    cfg = target(kind)
    r = np.deg2rad(cfg["roll"])
    shift = np.array(cfg.get("shift", (0.0, 0.0, 0.0)))
    base = np.array([np.cos(r), np.sin(r), 0.0])
    if cfg["axis"] == "x":
        base = np.roll(base, 1)
        if p.angles == 1:
            base = np.array([base[1], 0.0, base[2]])
            shift = np.array([shift[1], 0.0, shift[2]])
    return base, shift


def trials(a, sd, p, c, kind, seed=98541, n=DRAWS):
    """Exactly propagate independent complex Gaussian read noise through weighted
    sums for the two echo parities. Sum BEFORE complex reference rotation.
    Reestimate the RF phase independently in every trial. No quality veto.
    """
    base, pos = line(kind, p)
    x = np.arange(-100, 101) * 0.04
    M = evaluate(pos[None] + np.outer(x, base), p, c)
    space = scale(p) * sd
    w = polarities(p.echoes) * echo_weights(p)
    times = np.full(a.shape[1], p.pairs)
    times[[0, -1]] = p.ref
    stdev = sd / np.sqrt(2 * times)
    r = np.random.default_rng(seed)
    mean = [np.einsum("...k,k->...", a[..., i::2], w[i::2]) for i in range(2)]
    sigma = [np.linalg.norm(w[i::2]) * stdev for i in range(2)]
    stats = []
    weak = []
    images = []
    for f in range(0, n, 32):
        shape = (min(n - f, 32), *mean[0].shape)
        even, odd = [
            m + s * (r.standard_normal(shape) + 1j * r.standard_normal(shape))
            for m, s in zip(mean, sigma)
        ]
        refs = (even + odd)[..., [0, -1]]
        sigma_ref = np.hypot(*sigma)[0]
        weak.extend((abs(refs).min(axis=(1, 2)) < 3 * np.sqrt(2) * sigma_ref).tolist())
        rot = np.exp(-1j * np.angle(refs.mean(axis=-1, keepdims=True)))
        k = reorder(even * rot + (odd * rot).conj(), p, c)
        y = k.reshape(len(k), -1) @ M.T
        images.append(y.real)
        stats.extend(judge(x, t.real, space) for t in y)
    y = np.concatenate(images)
    response = y.mean(axis=0)
    err = y.std(axis=0)
    central = abs(x) < 0.41
    return dict(
        trials=n,
        separated=sum(b["pass_line"] for b in stats),
        three_peaks=sum(len(b["peaks_mm"]) == 3 for b in stats),
        any_low_reference_estimate=sum(weak),
        pass_and_reference=sum(b["pass_line"] and not u for b, u in zip(stats, weak)),
        estimated_linear_noise_mV=float(space),
        mc_noise_mV=float(np.median(err)),
        central_peak_mV=float(response[central].max()),
        central_peak_over_noise=float(response[central].max() / space),
        seed=seed,
    )


def middle(vol, p):
    return vol[len(vol) // 2] if p.angles > 1 else vol[:, 0, :]


def example(a, sd, p, c, kind, seed=NOISE_SEED):
    base, pos = line(kind, p)
    x = np.arange(-100, 101) * 0.04
    M = evaluate(pos[None] + np.outer(x, base), p, c)
    k = assemble(noise(a, sd, p, seed), p, c)
    y = (M @ k.ravel()).real
    result = judge(x, y, scale(p) * sd)
    return (
        k,
        x,
        y,
        dict(
            seed=seed,
            score=result,
            test_line_xyz=base.tolist(),
            point_xyz_mm=pos.tolist(),
            std_mV=float(sd * scale(p)),
        ),
    )


def metrics(p, c):
    return dict(
        fov_mm=p.fov,
        fov_z_mm=p.fovz if p.nz > 1 else None,
        grid_mm=[p.fov / p.nr, p.fovz / p.nz if p.nz > 1 else None],
        ideal_linear_FWHM_mm=[
            width(p, c, u) if keep else None
            for u, keep in zip(np.eye(3), [True, p.angles > 1, p.nz > 1])
        ],
        kspace_shape=p.shape,
        frames=p.shots,
        ADC_bytes=p.bytes,
        acquisition_min=p.minutes,
        minimum_with_rests_min=p.seconds / 60,
        peak_T_and_A_us=[int(np.max(abs(q))) for q in p.pulses(c)[:2]],
    )


def save_case(lab, name, kind, c, cuda, env=Conditions(), draws=DRAWS, extras=True, save=True):
    p = PLANS[name]
    spec = target(kind)
    s = capillaries(length=8.0, **spec)
    a, sd = run(lab, s, p, c, env, cuda)
    k, x, y, snap = example(a, sd, p, c, kind)
    h = dict(
        case=name + "-" + kind,
        preset=name,
        object=kind,
        geometry=dict(length=8.0, **spec),
        conditions=asdict(env),
        plan=asdict(p),
        cal=asdict(c),
        origin="simulated",
        sigma_single_echo_mV=sd,
        example=snap,
        metrics=metrics(p, c),
        noise={},
    )
    for mult in [1.0, 1.5, 2.0, 4.0] if extras else [1.0]:
        h["noise"][str(mult)] = trials(a, sd * mult, p, c, kind, n=draws)
    if save:
        image = linear(k, p, c, n=81, nz=81)
        ideal = middle(linear(assemble(a, p, c), p, c, n=81, nz=81), p)
        fn = OUT / (h["case"] + ".npz")
        np.savez_compressed(
            fn,
            metadata=json.dumps(h),
            kspace=k,
            signals_mV=a.astype("F"),
            volume=image.real.astype("f"),
            imaginary=middle(image, p).imag.astype("f"),
            no_read_noise=ideal.real.astype("f"),
            distance=x,
            profile=y,
        )
    return h


def run_all(lab, cuda=False):
    OUT.mkdir(exist_ok=True)
    t0 = time.time()
    c, calibration = calibrate(lab, cuda)
    save_json(OUT / "synthetic-calibration.json", calibration)
    cases = {}
    suite = [
        ("scout", "z"),
        ("detail", "z"),
        ("detail", "transverse"),
        ("detail", "fixed_shift"),
        ("detail", "fixed_gap"),
        ("detail", "fixed_filled"),
        ("detail", "fixed_one"),
        ("detail", "fixed_water"),
        ("water", "fixed_water"),
        ("water", "fixed_water_gap"),
        ("plant", "fixed_plant"),
        ("end", "x"),
        ("end", "oblique"),
        ("end", "gap"),
        ("end", "filled"),
        ("volume", "x"),
        ("volume", "y"),
        ("volume", "z"),
        ("volume", "gap"),
        ("volume", "filled"),
        ("volume", "one"),
        ("volume", "oblique"),
        ("volume", "tilted"),
        ("volume", "water"),
        ("deep", "x"),
        ("deep", "y"),
        ("deep", "z"),
        ("deep", "gap"),
        ("wide-side", "z"),
        ("wide", "x"),
    ]
    for name, kind in suite:
        t = time.time()
        h = save_case(
            lab,
            name,
            kind,
            c,
            cuda,
            extras=kind
            in ("x", "y", "z", "gap", "fixed_gap", "oblique", "fixed_water", "fixed_plant"),
        )
        cases[h["case"]] = h
        print(
            h["case"],
            round(time.time() - t, 1),
            [q["separated"] for q in h["noise"].values()],
            round(h["noise"]["1.0"]["central_peak_over_noise"], 2),
            flush=True,
        )
    save_json(
        OUT / "trials.json",
        dict(
            origin="synthetic only",
            calibration=calibration,
            field=lab.variation,
            assumptions="Fixed magnet pack. 8 mm liquid length. Noise-only repeats of the same acquisition. Known line. No online drift or reference veto. Peak test replicated for controls.",
            seed_case=NOISE_SEED,
            draws=DRAWS,
            cases=cases,
        ),
    )
    print("wall time", time.time() - t0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    args = parser.parse_args()
    run_all(echo.Laboratory(), args.cuda)
