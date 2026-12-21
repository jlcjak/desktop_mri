"""Synthetic leaf trial for the saved 36 mT multi-echo console. Offline only.
Reuses the original 3D specimen, the magnetic field solver, pulses, noise
model, calibration and Fourier reconstruction. No shape prior enters the image.
"""

from pathlib import Path
import math, sys, json, time, argparse
from dataclasses import asdict
import numpy as np

D = Path(__file__).resolve().parent
X = D.parent
MM = X / "millimeter"
sys.path[:0] = [
    str(MM / "validation"),
    str(MM / "host"),
    str(X / "engineering"),
    str(X / "console"),
]
from mm_study import metrics, PLANS, Plan, Cal, echo, assemble, linear, run, noise, scale
from specimen import surface, leaf, outline as outline
from combine import references, echo_weights
from scipy.special import roots_legendre

C = Cal(**json.loads((MM / "output" / "synthetic-calibration.json").read_text())["cal"])
PLANS2 = {
    # Research-only extended fields, within the model's pulse window. These
    # are not added to the instrument software.
    "face": Plan(1, 23, 33, 16.8, 24.0, 3700, 6, 144, tr=0.60),
    "face-long": Plan(1, 23, 33, 16.8, 24.0, 3700, 20, 256, tr=0.60),
    "face-deep": Plan(1, 23, 33, 16.8, 24.0, 3700, 60, 512, tr=0.60),
    "full": Plan(22, 23, 31, 17.0, 24.0, 3700, 4, 96, tr=0.42),
    **{k: PLANS[k] for k in ("slices", "volume", "deep", "plant", "wide-side")},
}
# name -> plan, spatial scale (all directions), fractional assigned internal contrast
CASES = {
    "face-deep": ("face-deep", 1.0, 1.0),
    "face-deep-null": ("face-deep", 1.0, 0.0),
    "face-deep-muted": ("face-deep", 1.0, 0.25),
    "face-deep-stem": ("face-deep", 1.0, 1.0),
    "section3d": ("deep", 1.0, 1.0),
    "section3d-null": ("deep", 1.0, 0.0),
    "section3d-stem": ("deep", 1.0, 1.0),
    "section3d-muted": ("deep", 1.0, 0.25),
    "face": ("face", 1.0, 1.0),
    "face-null": ("face", 1.0, 0.0),
    "face-muted": ("face", 1.0, 0.25),
    "face-long": ("face-long", 1.0, 1.0),
    "face-long-null": ("face-long", 1.0, 0.0),
    "full": ("full", 1.0, 1.0),
    "full-null": ("full", 1.0, 0.0),
    "small": ("deep", 0.6, 1.0),
    "small-null": ("deep", 0.6, 0.0),
    "small-slices": ("slices", 0.6, 1.0),
    "small-volume": ("volume", 0.6, 1.0),
    "small-face": ("wide-side", 0.6, 1.0),
    "section": ("plant", 1.0, 1.0),
    "section-null": ("plant", 1.0, 0.0),
    "section-muted": ("plant", 1.0, 0.25),
    "section-stem": ("plant", 1.0, 1.0),
    "face-stem": ("face", 1.0, 1.0),
    "face-long-stem": ("face-long", 1.0, 1.0),
    "face-long-muted": ("face-long", 1.0, 0.25),
    "full-stem": ("full", 1.0, 1.0),
    "full-muted": ("full", 1.0, 0.25),
    "small-stem": ("deep", 0.6, 1.0),
    "patch": ("wide-side", 1.0, 1.0),
    "patch-null": ("wide-side", 1.0, 0.0),
    "patch-muted": ("wide-side", 1.0, 0.25),
    "patch-stem": ("wide-side", 1.0, 1.0),
}


def make(s, contrast, fixed, section=False, fine=False, stem_only=False):
    # Uniform XZ grid, Gauss quadrature in Y between the two leaf surfaces.
    # The wet envelope is identical at all contrasts including the null.
    step = 0.125 if fine else 0.20
    h = 32 if fine else 20
    x, z = np.meshgrid(
        np.arange(-math.ceil(7.5 / step), math.ceil(7.5 / step) + 1) * step,
        np.arange(-math.ceil(11 / step), math.ceil(11 / step) + 1) * step,
    )
    if section:
        # Cells tile the cropped test square without a partial row at the edges.
        g = np.arange(-float(section) + step / 2, float(section), step)
        x, z = np.meshgrid(g, g)
    t, b, *_ = surface(x, z)
    use = t > b + 1.0e-4
    x, z, t, b = [q[use, None] for q in (x, z, t, b)]
    a, w = roots_legendre(h)
    y = (t + b) * 0.5 + (t - b) * 0.5 * a
    x, y, z = np.broadcast_arrays(x, y, z)
    dens, t1, t2 = leaf(x, y, z)
    if stem_only:
        _, _, _, stem, r0, _, _ = surface(x, z)
        vascular = stem * np.exp(-(((a + 0.022) / 0.56) ** 2))
        dens = (
            0.32
            + 0.052 * (1 - r0)
            + 0.084 * np.maximum(a, 0)
            + 0.19 * np.exp(-(((np.abs(a) - 0.84) / 0.12) ** 2))
            + 0.055 * stem
            + 0.50 * vascular
        )
        t1 = 0.625 - 0.21 * vascular
        t2 = 0.031 + 0.08 * vascular
    if contrast != 1:
        # Keep outer geometry, skin and non-vascular background exactly.
        # Remove the directly assigned rib and vascular amplitude/T1/T2 terms.
        _, _, _, _, r0, _, _ = surface(x, z)
        bg = (
            0.32
            + 0.052 * (1 - r0)
            + 0.084 * np.maximum(a, 0)
            + 0.19 * np.exp(-(((np.abs(a) - 0.84) / 0.12) ** 2))
        )
        dens = bg + contrast * (dens - bg)
        t1 = 0.625 + contrast * (t1 - 0.625)
        t2 = 0.031 + contrast * (t2 - 0.031)
    vol = (t - b) * 0.5 * w * (step * s) ** 2 * s / 1000.0
    # Quarter turn about +Z so width points to +Y in the fixed projection.
    pts = np.column_stack([q.ravel() for q in ((-y, x, z) if fixed else (x, y, z))]) * s
    return (pts, (dens * vol).ravel(), t1.ravel(), t2.ravel()), float(vol.sum())


def calc(lab, name, cuda, fine=False):
    start = time.monotonic()
    key, s, r = CASES[name]
    p = PLANS2[key]
    fixed = p.angles == 1
    half = {"section": 4.0, "patch": 6.0, "section3d": 4.0}.get(name.split("-")[0], False)
    obj, vol = make(s, r, fixed, half, fine, name.endswith("-stem"))
    a, sd = run(lab, obj, p, C, cuda=cuda)
    k = assemble(noise(a, sd, p, 626), p, C)
    v = linear(k, p, C, 81, 121).real
    assert np.isfinite(v).all()
    sig = float(sd * scale(p))
    refsig = sd * np.linalg.norm(echo_weights(p)) / np.sqrt(2 * p.ref)
    report = dict(
        name=name,
        preset=key,
        programmed=key in PLANS,
        plan=asdict(p),
        metrics=metrics(p, C),
        geometry_scale=s,
        vein_contrast_factor=r,
        section=bool(half),
        crop_mm=2 * half,
        stem_only=name.endswith("-stem"),
        origin="simulated only",
        visual_seed=626,
        positions=len(obj[0]),
        physical_ml=vol,
        calibration=asdict(C),
        single_echo_sd_mV=sd,
        signed_noise_mV=sig,
        peak_to_noise=float(v.max() / sig),
        min_noiseless_reference_in_sigma=float(np.min(abs(references(a, p))) / refsig),
        bounds_mm=np.array([obj[0].min(axis=0), obj[0].max(axis=0)]).tolist(),
        radial_mm=float(np.hypot(*obj[0][:, :2].T).max()),
        input_mL_equiv=float(obj[1].sum()),
    )
    print(
        name,
        len(obj[0]),
        "points",
        f"{p.seconds / 3600:.2f} h, peak/noise = {v.max() / sig:.1f}, min ref {report['min_noiseless_reference_in_sigma']:.1f}, computed in {time.monotonic() - start:.1f} s",
        flush=True,
    )
    tag = name + ("-fine" if fine else "")
    np.savez_compressed(D / (tag + ".npz"), signals=a, k=k, metadata=json.dumps(report))
    return report


def read(name):
    with np.load(D / (name + ".npz")) as z:
        j = json.loads(str(z["metadata"]))
        return Plan(**j["plan"]), z["signals"], z["k"], j


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("cases", nargs="*")
    arg.add_argument("--cuda", action="store_true")
    arg.add_argument("--fine", action="store_true")
    args = arg.parse_args()
    lab = echo.Laboratory()
    for n in args.cases or list(CASES):
        calc(lab, n, args.cuda, args.fine)
