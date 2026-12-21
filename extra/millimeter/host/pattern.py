"""Read a 4 by 4 rack with unknown contents from a signed projection.
Only physical geometry and the independently established positive polarity enter.
"""

import numpy as np
from profiles import evaluate, scale
from combine import assemble
from dataclasses import replace


def sites(pitch=2.0, offset=(0.0, 0.0), twist=0.0):
    if not (
        1.9 <= pitch <= 2.1
        and abs(twist) <= 8.0
        and len(offset) == 2
        and np.isfinite(offset).all()
        and max(abs(np.asarray(offset))) <= 0.6
    ):
        raise ValueError("Survey the array before use")
    t = (np.arange(4) - 1.5) * pitch
    u, v = np.meshgrid(t, -t)
    a = np.deg2rad(twist)
    u, v = u * np.cos(a) - v * np.sin(a) + offset[0], u * np.sin(a) + v * np.cos(a) + offset[1]
    return np.column_stack((u.ravel(), np.zeros(16), v.ravel()))


def classify(values, std):
    """Fixed rule in signed signal units. No dictionary or target count.
    Normalized by the mean of the three brightest sites, with a noise floor.
    A filled or empty site needs at least one standard error of headroom to be called.
    """
    if not (np.isfinite(values).all() and np.isfinite(std) and std > 0 and values.shape[-1] == 16):
        raise ValueError("Expected 16 finite site readings and a positive noise estimate")
    highest = np.sort(values, axis=-1)[..., -3:].mean(axis=-1, keepdims=True)
    threshold = np.maximum(3.5 * std, 0.47 * highest)
    margin = (values - threshold) / std
    calls = np.where(abs(margin) < 1.0, -1, (margin > 0).astype(int))
    # Fewer than three clear positives violates the declared task.
    # An empty-looking, weak projection must not return a spurious all-dark code.
    eligible = (values >= 5.0 * std).sum(axis=-1, keepdims=True) >= 3
    return np.where(eligible, calls, -1), margin


def read(k, p, c, noise, pitch=2.0, offset=(0.0, 0.0), twist=0.0):
    if p.angles != 1 or p.nz == 1:
        raise ValueError("Use a fixed T-Z projection")
    pos = sites(pitch, offset, twist)
    y = (evaluate(pos, p, c) @ k.ravel()).real
    bits, margins = classify(y, noise)
    return dict(
        cells=bits.reshape(4, 4).tolist(),
        mV=y.reshape(4, 4).tolist(),
        noise_mV=noise,
        margin_in_standard_errors=margins.reshape(4, 4).tolist(),
    )


def classify_array(arrays, p, c, pitch=2.0, offset=(0.0, 0.0), twist=0.0):
    from analysis_mm import standard_error

    sigma = standard_error(arrays, p, c)
    evidence = {}
    for name, n, nc in [
        ("full", p.pairs, p.ref),
        ("odd", (p.pairs + 1) // 2, (p.ref + 1) // 2),
        ("even", p.pairs // 2, p.ref // 2),
    ]:
        k = arrays["kspace"] if name == "full" else assemble(arrays[name], p, c)
        std = sigma * scale(replace(p, pairs=n, ref=nc)) / scale(p)
        evidence[name] = read(k, p, c, std, pitch, offset, twist)
    a = np.stack([m["cells"] for m in evidence.values()])
    out = np.where(np.all(a == a[0], axis=0), a[0], -1)
    return dict(
        grid=out.tolist(),
        unresolved=int((out < 0).sum()),
        evidence=evidence,
        description="Image order from +Z to -Z, left to right with increasing T. 1 bright, 0 dark, -1 unresolved or disagreeing splits.",
        pitch_mm=pitch,
        offset_T_Z_mm=list(offset),
        twist_deg=twist,
        limitation="Assumes known location and spacing, at least three filled channels, one liquid and a fixed orientation. Never picks a template. Check the original image, reference quality and missing-channel control.",
    )


def format_grid(cells):
    return "\n".join(" ".join({0: ".", 1: "#", -1: "?"}[i] for i in row) for row in cells)
