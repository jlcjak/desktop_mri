"""Independent first-order gradient calibration from a translated sealed test tube."""

from dataclasses import asdict, replace
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from encoding import PLANS, Cal, coords


def centre(k, p, c):
    """Locate a single compact symmetric object by continuous phase correlation.
    Return uncorrected apparent coordinates in mm, including any coil offsets.
    """
    if k.shape != p.shape or p.angles != 1 or p.nz < 5 or p.nr < 5 or not np.isfinite(k).all():
        raise ValueError("Need a complete fixed-view T and A calibration")
    _, _, kz, ky = coords(p, c)
    K = np.column_stack([x.ravel() for x in np.meshgrid(ky, kz)])
    y = k.ravel()
    total = np.sum(abs(y))
    if total <= 0:
        raise ValueError("Empty calibration")

    def score(u):
        v = np.exp(2j * np.pi * (K @ u)) * y / total
        return float(-v.real.sum()), 2 * np.pi * v.imag @ K

    # Coarse search covers the calibration field. No known coordinates in the fit.
    guess = np.linspace(-5.4, 5.4, 19)
    grid = np.stack(np.meshgrid(guess, guess), axis=-1).reshape(-1, 2)
    s = (np.exp(2j * np.pi * grid @ K.T) @ y).real
    fit = minimize(
        score, grid[np.argmax(s)], bounds=((-5.7, 5.7),) * 2, jac=True, method="L-BFGS-B"
    )
    if not fit.success or -fit.fun < 0.66 or np.max(abs(fit.x)) > 5.5:
        raise ValueError(
            "Poorly localized reference. Check for aliasing, noise, a second signal or position error."
        )
    return fit.x, float(-fit.fun)


def fit(positions, apparent, c=Cal(), limit=0.25):
    """Rows 0..4 are the training placements. Only the remaining rows are holdouts."""
    x, y = np.asarray(positions, float), np.asarray(apparent, float)
    if (
        x.ndim != 2
        or len(x) < 6
        or x.shape[1] != 2
        or x.shape != y.shape
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
        or abs(x).max() > 3.8
    ):
        raise ValueError(
            "Need measured y,z for five training placements and one or more independent checks"
        )
    if (
        np.any(x[:5].min(axis=0) > -1.6)
        or np.any(x[:5].max(axis=0) < 1.6)
        or np.linalg.cond(np.c_[x[:5], np.ones(5)]) > 6
    ):
        raise ValueError("Cover both signs of T and A with independent translations")
    if np.min(np.linalg.norm(x[5:, None, :] - x[None, :5, :], axis=-1), axis=1).min() < 0.75:
        raise ValueError("Use a different check placement, away from fit points")
    gain = []
    centre = []
    for i in range(2):
        a, b = np.polyfit(x[:5, i], y[:5, i], 1)
        if not 0.73 < a < 1.27:
            raise ValueError("Unexpected gradient direction or strength")
        gain.append(a)
        centre.append(b / a)
    out = replace(
        c, gt=c.gt * gain[0], gx=c.gx * gain[0], ga=c.ga * gain[1], off_t=centre[0], off_a=centre[1]
    ).validate()
    residual = y / np.asarray(gain) - np.asarray(centre) - x
    if np.max(abs(residual)) > limit:
        raise ValueError(f"Excess fit or independent position error (mm): {residual.tolist()}")
    return out, dict(
        measured_yz_mm=x.tolist(),
        nominal_encoding_yz_mm=y.tolist(),
        residual_mm=residual.tolist(),
        worst_fit_axis_mm=float(np.max(abs(residual[:5]))),
        worst_heldout_axis_mm=float(np.max(abs(residual[5:]))),
        prescribed_limit_mm=limit,
        fit_placements=5,
        holdouts=len(x) - 5,
    )


def from_paths(file):
    import csv
    from session import replay, digest

    path = Path(file)
    known = []
    found = []
    runs = []
    seen = set()
    start = None
    owner = None
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["run", "y_mm", "z_mm"]:
            raise ValueError("Use the placements.csv header unchanged")
        for row in reader:
            if None in row or not all(row.values()):
                raise ValueError("Supply measured calibration positions")
            src = (path.parent / row["run"]).resolve()
            if str(src) in runs:
                raise ValueError("Repeated path in calibration")
            runs.append(str(src))
            j, kind, stats, arrays = replay(src)
            if j.pilot or j.plan != replace(PLANS["cal"], tr=j.plan.tr) or stats["flags"]:
                raise ValueError("Use clean cal runs with the same acquisition settings")
            if start is None:
                start = j
                owner = kind
            if j != start or kind != owner:
                raise ValueError("Mixed calibration settings or origins")
            sha = digest(src / "wire.bin")
            if sha in seen:
                raise ValueError("The same raw scan was used twice for calibration")
            seen.add(sha)
            apparent, _ = centre(arrays["kspace"], j.plan, j.cal)
            known.append([float(row["y_mm"]), float(row["z_mm"])])
            found.append(apparent)
    cal, detail = fit(known, found, start.cal if start else Cal())
    return dict(
        schema="mm-cal-1",
        origin=owner,
        cal=asdict(cal),
        width=start.width,
        hz=start.hz,
        check=detail,
    )
