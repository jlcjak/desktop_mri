"""Single-run reader export. This module has no dependency on example images."""

import base64
import json
import numpy as np
from pathlib import Path
from profiles import freq, weights
from encoding import viewspace


def encode(a):
    return base64.b64encode(np.ascontiguousarray(a, dtype="<f4").tobytes()).decode("ascii")


def pack_waves(k, p, c, sd, rotate=False):
    hz = freq(p, c).reshape(*p.shape, 3)
    v = (viewspace(k, p, c) * weights(p)).transpose(0, 2, 1).reshape(-1, p.nz)
    xy = hz[:, 0, :, :2].reshape(-1, 2)
    z = hz[0, :, 0, 2]
    typ = "fixed" if p.angles == 1 else ("end" if p.nz == 1 else "volume")
    fixed_z = typ == "fixed" and rotate
    # Store normalized complex samples as real and imaginary pairs in mV.
    signal = np.stack((v.real, v.imag), axis=-1)
    return dict(
        mode=typ,
        w=p.fov,
        h=p.fovz,
        angles=p.angles,
        nt=p.nr,
        nz=p.nz,
        nzbars=p.nz,
        xy=encode(xy),
        z=encode(z),
        v=encode(signal),
        sd=sd,
        rotate=fixed_z,
        minutes=round(p.seconds / 60),
        time=p.tr,
    )


def write_run(folder, k, p, c, origin, meta, level):
    if origin not in ("hardware", "emulated"):
        raise ValueError("Only replayed runs can be exported here")
    sd = meta["linear_noise_mV"]
    if not np.isfinite(sd) or sd <= 0:
        raise ValueError("A positive measured standard error is required for the reader")
    fields = pack_waves(k, p, c, sd)
    flags = meta["flags"]
    hold = " · QUALITY HOLD" if flags else ""
    label = ("Hardware capture" if origin == "hardware" else "Emulation only") + hold
    if p.angles == 1:
        title = "Stationary projection"
    elif p.nz == 1:
        title = "End projection"
    else:
        title = "Volume scan"
    scale = (
        "Nominal spatial scale. Measure the gradient response before interpreting distances."
        if c.off_a == 1.06 and c.off_t == 0
        else "Spatial scale uses this run’s calibration. Independently check the sample dimensions."
    )
    note = (
        ("Hold for review. " + ", ".join(flags))
        if flags
        else "Raw records replayed. A matching replay proves consistency of the files. Confirm the liquid signal with a blank and independent repositioning."
    )
    family = dict(
        label="Run",
        title=title,
        body=scale,
        items=[dict(key="run", label="Scan", note=note)],
        white=max(5 * sd, float(level)),
    )
    fields["minutes"] = round(meta["projected_full_scan_minutes"])
    root = dict(families=[family], data={"run": fields}, initial=0, run=dict(label=label))
    text = Path(__file__).with_name("viewer.template").read_text()
    # The origin and any quality hold also remain visible with scripts disabled.
    text = (
        text.replace("Simulation only · No measured images", label)
        .replace("36 mT</span>", "mm-2</span>")
        .replace("inspect the saved simulation", "inspect the replayed data")
    )
    raw = json.dumps(root, allow_nan=False).replace("<", "\\u003c")
    (folder / "view.html").write_text(text.replace("___ACQUISITIONS___", raw), encoding="utf-8")
