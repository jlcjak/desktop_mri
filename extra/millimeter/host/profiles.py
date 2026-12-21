"""Independent, signed profiles through continuous linear Fourier sums."""

from __future__ import annotations
import numpy as np
from encoding import coords, viewspace
from combine import echo_weights
from scipy.signal import find_peaks


def weights(p):
    def tap(n):
        return (1.0 - p.taper) + p.taper * np.hanning(n + 2)[1:-1]

    wr = tap(p.nr)
    if p.angles > 1:
        d = abs(np.arange(p.nr) - p.nr // 2).astype(float)
        d[p.nr // 2] = 0.25
        wr *= d
    w = wr * tap(p.nz)[:, None]
    return np.broadcast_to(w / (w.sum() * p.angles), p.shape)


def scale(p):
    """Std of signed noise, per unit single-window quadrature std. Fixed reference phase."""
    w = weights(p)
    n = np.full(p.shape, p.pairs, dtype=float)
    n[:, p.nz // 2, p.nr // 2] = p.ref * 2
    return np.sqrt(np.sum(w * w / (2 * n)) * np.sum(echo_weights(p) ** 2))


def freq(p, c):
    x, y, z, r = coords(p, c)
    if p.angles == 1:
        x = r[None, :] * np.hypot(c.gt, c.gx) / abs(c.gt)
        y = np.zeros_like(x)
    return np.column_stack(
        [
            np.broadcast_to(k, p.shape).ravel()
            for k in (x[:, None, :], y[:, None, :], z[None, :, None])
        ]
    )


def evaluate(xyz, p, c):
    k = freq(p, c)
    offset = viewspace(np.ones(p.shape), p, c)
    return np.exp(2j * np.pi * (xyz @ k.T)) * (weights(p) * offset).ravel()


def width(p, c, d):
    k = freq(p, c) @ d
    w = weights(p).ravel()
    from scipy.optimize import brentq

    return float(
        2 * brentq(lambda x: np.cos(2 * np.pi * k * x) @ w - 0.5, 0.01, min(4, p.fov * 0.49))
    )


def judge(x, y, sigma, centres=(-2.0, 0.0, 2.0)):
    """Find all significant maxima in the specified signed profile.
    This scores evidence on a predeclared line, NOT a search for unknown shapes.
    The same thresholds apply to blanks and missing-feature controls.
    """
    if sigma <= 0 or not np.isfinite(sigma) or not np.isfinite(y).all():
        raise ValueError("Need a measured positive noise deviation and a finite signed trace")
    peaks = find_peaks(y, height=3 * sigma, prominence=2 * sigma)[0]
    points = x[peaks]
    ratios = []
    cnr = []
    shift = None
    if len(points) == len(centres):
        shift = float(np.max(abs(points - centres)))
        for p, q in zip(peaks, peaks[1:]):
            low = y[p : q + 1].min()
            high = min(y[p], y[q])
            ratios.append(float(low / high))
            cnr.append(float((high - low) / sigma))
    worst = max(ratios, default=None)
    mincnr = min(cnr, default=None)
    success = bool(
        shift is not None and shift <= 0.4 and (worst is None or (worst <= 0.70 and mincnr >= 3))
    )
    return dict(
        pass_line=success,
        peaks_mm=points.tolist(),
        max_deviation_mm=shift,
        highest_valley_fraction=worst,
        min_dip_over_noise=mincnr,
    )


def dark_score(line, sigma):
    # At surveyed feature and interposed oil centres. Require both neighbouring
    # oil signals high enough to detect the central hole and its neighbours.
    # No target-specific correction, peak finding or subtraction of the control.
    line = np.asarray(line)
    if (
        line.ndim == 0
        or line.shape[-1] != 5
        or not np.isfinite(line).all()
        or not (np.isfinite(sigma) and sigma > 0)
    ):
        raise ValueError("Supply the five signed rod and liquid sites and positive noise")
    rods = line[..., ::2]
    wet = line[..., 1::2]
    rise = np.stack(
        [
            wet[..., 0] - rods[..., 0],
            wet[..., 0] - rods[..., 1],
            wet[..., 1] - rods[..., 1],
            wet[..., 1] - rods[..., 2],
        ],
        axis=-1,
    )
    return (
        (np.min(rise, axis=-1) >= 3.0 * np.sqrt(2.0) * sigma)
        & (np.min(wet, axis=-1) >= 5.0 * sigma)
        & (
            (rods[..., 0] < 0.75 * wet[..., 0])
            & (rods[..., 2] < 0.75 * wet[..., 1])
            & (rods[..., 1] < 0.75 * np.min(wet, axis=-1))
        )
    )
