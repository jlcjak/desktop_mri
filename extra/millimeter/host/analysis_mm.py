"""Checks on signed linear images and independent alternating pairs."""

from __future__ import annotations
from dataclasses import replace
from pathlib import Path
import numpy as np
from encoding import linear, axis
from combine import assemble, order_indices
from profiles import scale, weights, judge, evaluate, width
from integrity import compare
from session import replay, save_json


def standard_error(arrays, p, c):
    v = arrays["pair_mean_variance"]
    if not (v.shape == (p.angles, p.nz * p.nr + 1) and np.isfinite(v).all() and (v > 0).all()):
        raise ValueError("Invalid pair variance")
    k = np.empty((p.angles, p.nr * p.nz))
    ix = order_indices(p, c)
    k[:, ix] = v[:, :-1]
    k[:, ix[0]] = 0.25 * (v[:, 0] + v[:, -1])
    # Phase rotations are estimated from noisy references. This estimate
    # assumes constant reference phase and independent circular read noise.
    return float(np.sqrt((k.reshape(p.shape) * weights(p) ** 2).sum()))


def triplet_check(
    arrays, p, c, axis_name, offset=(0.0, 0.0, 0.0), centres=(-2.0, 0.0, 2.0), *, dark=False
):
    """Test a line specified BEFORE acquisition, never pick the best line.
    XYZ are laboratory axes at the start angle. For a fixed projection use
    T in place of X. A projected coordinate has no recovered depth.
    """
    axes = (
        {"T": 0, "Z": 2}
        if p.angles == 1
        else ({"X": 0, "Y": 1} if p.nz == 1 else {"X": 0, "Y": 1, "Z": 2})
    )
    if axis_name not in axes:
        raise ValueError("Choose an encoded axis: " + ", ".join(axes))
    dim = axes[axis_name]
    pos = np.asarray(offset, dtype=float)
    if (
        pos.shape != (3,)
        or not np.isfinite(pos).all()
        or pos[dim] != 0
        or (p.angles == 1 and pos[1] != 0)
        or (p.nz == 1 and pos[2] != 0)
    ):
        raise ValueError("Offset must be in the encoded plane perpendicular to the test line")
    fov = np.array([p.fov, p.fov, p.fovz])
    if (np.abs(pos) + 0.5 > fov * 0.5).any():
        raise ValueError("Outside selected field")
    x = np.arange(-100, 101) * 0.04
    if len(centres) != 3 or not (np.all(np.diff(centres) > 1.0) and np.max(np.abs(centres)) < 3.0):
        raise ValueError("Supply three surveyed centres within ±3 mm in increasing order")
    coords = pos + np.outer(x, np.eye(3)[dim])
    M = evaluate(coords, p, c)
    sd = standard_error(arrays, p, c)
    out = {}
    if dark:
        from profiles import dark_score

        wet = (np.asarray(centres)[1:] + np.asarray(centres)[:-1]) / 2
        test_x = np.array([centres[0], wet[0], centres[1], wet[1], centres[2]])
        test = evaluate(pos + np.outer(test_x, np.eye(3)[dim]), p, c)
    for name, n, nc in [
        ("full", p.pairs, p.ref),
        ("odd", (p.pairs + 1) // 2, (p.ref + 1) // 2),
        ("even", p.pairs // 2, p.ref // 2),
    ]:
        k = arrays["kspace"] if name == "full" else assemble(arrays[name], p, c)
        y = (M @ k.ravel()).real
        sigma = sd * scale(replace(p, pairs=n, ref=nc)) / scale(p)
        if dark:
            values = (test @ k.ravel()).real
            result = dict(
                pass_line=bool(dark_score(values, sigma)),
                sites_mm=test_x.tolist(),
                sites_mV=values.tolist(),
            )
        else:
            result = judge(x, y, sigma, centres)
        out[name] = dict(**result, estimated_noise_mV=sigma, trace_mV=y.tolist())
    return dict(
        pass_all=all(r["pass_line"] for r in out.values()),
        axis=axis_name,
        feature="dark rods" if dark else "bright channels",
        measured_mm=list(centres),
        offset=list(offset),
        distance_mm=x.tolist(),
        scores=out,
        limitation="Known-line screen. Splits share the same assembly and slow drift. Repeat with a physical blank, missing centre and a new placement.",
    )


def probe_check(blank, wet):
    a, ka, sa, ra = replay(Path(blank))
    b, kb, sb, rb = replay(Path(wet))
    if a != b or ka != kb or not a.pilot or Path(blank).resolve() == Path(wet).resolve():
        raise ValueError("Use distinct matching blank and liquid probes")
    from session import digest

    if digest(Path(blank) / "wire.bin") == digest(Path(wet) / "wire.bin"):
        raise ValueError("A copied pilot is not an independent wet test")
    r = compare(ra["reference"][0], rb["reference"][0])
    measured = sb["references"][0]
    ratio = measured["complex_snr"] * np.sqrt(a.plan.ref / a.pilot)
    why = r["flags"] + measured["flags"] + sa["flags"] + sb["flags"]
    if ratio < 6:
        why.append("projected reference less than twice the minimum contrast margin")
    if a.plan.echoes != 24:
        why.append("short train check only, repeat with the intended echo count")
    tr = max(float(x["frame_interval_q05_50_95_max_s"][2]) for x in (sa, sb))
    if tr > 1.12 * a.plan.tr:
        why.append("link or host too slow for scheduled repetition, increase TR and repeat")
    return dict(
        origin=kb,
        pair_count=a.pilot,
        comparison=r,
        wet_reference=measured,
        projected_reference_snr=float(ratio),
        measured_tr95_s=tr,
        full_scan_min_by_tr95=(tr * a.plan.shots + 5 * a.plan.angles) / 60,
        hold_reasons=why,
        note="A good central response cannot predict high-spatial-frequency contrast or prove that the signal is magnetic resonance.",
    )


def overview(p, c):
    dims = [("T" if p.angles == 1 else "X", 0)]
    if p.angles > 1:
        dims.append(("Y", 1))
    if p.nz > 1:
        dims.append(("Z", 2))
    t, a, pos = p.pulses(c)
    return dict(
        nominal_duration_s=p.seconds,
        duration_without_rests_s=p.shots * p.tr,
        raw_ADC_bytes=p.bytes,
        shot_count=p.shots,
        dimensions=p.shape,
        echoes=p.echoes,
        T_us=t.tolist(),
        A_us=a.tolist(),
        steps_after_takeup=pos.tolist(),
        encoding_ms=p.tau / 1000.0,
        ideal_response_width_mm={n: width(p, c, np.eye(3)[q]) for n, q in dims},
        sample_spacing_mm={n: (p.fov / p.nr if q != 2 else p.fovz / p.nz) for n, q in dims},
        measure="Projection through sample" if p.angles == 1 or p.nz == 1 else "Volume",
        note="Ideal central response excludes noise and field errors. Times exclude transfer delays, setup and rotation.",
    )


def render(k, p, c, origin, folder, *, summary=None, hold=False):
    """Signed data saved in full. Display floors negative values only."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    v = linear(k, p, c, n=105, nz=145 if p.nz > 1 and p.angles > 1 else 105)
    x = axis(v.shape[2], p.fov)
    y = axis(v.shape[1], p.fov)
    z = axis(v.shape[0], p.fovz)
    np.savez_compressed(
        folder / "linear.npz",
        signed=v.real,
        imaginary=v.imag,
        x_mm=x,
        y_mm=y,
        z_mm=z,
        origin=origin,
        first_axis="T" if p.angles == 1 else "X",
    )
    sides = (
        [(v[:, 0], p.fov, p.fovz, "T", "Z")]
        if p.angles == 1
        else [(v[len(z) // 2], p.fov, p.fov, "X", "Y")]
    )
    if len(z) > 1 and p.angles > 1:
        sides.extend(
            [
                (v[:, len(y) // 2], p.fov, p.fovz, "X", "Z"),
                (v[:, :, len(x) // 2], p.fov, p.fovz, "Y", "Z"),
            ]
        )
    fig = Figure(figsize=(5.4 * len(sides), 5.8), dpi=140, facecolor="#f4f4ef")
    FigureCanvasAgg(fig)
    vmax = max(s.real.max() for s, *_ in sides)
    for i, (s, w, h, l, b) in enumerate(sides):
        ax = fig.add_subplot(1, len(sides), i + 1)
        ax.imshow(
            s.real,
            cmap="gray",
            vmin=0,
            vmax=max(1e-14, vmax),
            origin="lower",
            extent=(-w / 2, w / 2, -h / 2, h / 2),
            interpolation="bilinear",
        )
        ax.set_xlabel(l + " (mm)")
        ax.set_ylabel(b + " (mm)")
    fig.suptitle(
        origin.upper()
        + ("  /  QUALITY HOLD" if hold else "")
        + "   ·   "
        + ("Projection" if len(sides) == 1 else "Central planes")
    )
    fig.tight_layout(pad=1.5)
    fig.savefig(folder / "image.png")
    if summary is not None:
        save_json(folder / "analysis.json", summary)
    return v


def step_check(arrays, p, c):
    """Test the stepped pack at fixed ±4 mm depths and three X sites.
    The calculation observes the two possible orders and an inconclusive case.
    There is no search for a suitable plane or direction.
    """
    if p.nz == 1 or p.angles == 1 or p.fovz < 10:
        raise ValueError("This test requires a 3D scan encompassing both declared depths")
    locs = np.array([(x, 0.0, z) for z in (-4.0, 0.0, 4.0) for x in (-2.0, 0.0, 2.0)])
    M = evaluate(locs, p, c)
    sd = standard_error(arrays, p, c)
    evidence = {}
    for name, n, nc in [
        ("full", p.pairs, p.ref),
        ("odd", (p.pairs + 1) // 2, (p.ref + 1) // 2),
        ("even", p.pairs // 2, p.ref // 2),
    ]:
        k = arrays["kspace"] if name == "full" else assemble(arrays[name], p, c)
        if k.shape != p.shape or not np.isfinite(k).all():
            raise ValueError("Check spatial data")
        sigma = sd * scale(replace(p, pairs=n, ref=nc)) / scale(p)
        y = (M @ k.ravel()).real.reshape(3, 3)
        score = (y[0] - y[2]) * [1.0, -1.0, 1.0] / (sigma * np.sqrt(2.0))
        order = (
            "middle toward cap"
            if np.min(score) > 3.0
            else ("outer pair toward cap" if np.max(score) < -3.0 else "inconclusive")
        )
        evidence[name] = dict(
            order=order,
            samples_mV=y.tolist(),
            signed_contrast=score.tolist(),
            estimated_noise_mV=sigma,
        )
    orders = set(v["order"] for v in evidence.values())
    return dict(
        locations_mm=locs.tolist(),
        profiles=evidence,
        agreement=orders.pop() if len(orders) == 1 else "inconclusive",
        limitation="All three signed depth differences must exceed three times sqrt(2) times the estimated noise in the expected direction. Approximate, no correction for correlated image noise. Verify with a reversed and a flat control. This is a 3 mm displacement test.",
    )
