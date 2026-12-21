"""Independent check from the routed copper and laboratory-frame spins to signed positions.
Physical directions and step counts must still be measured on each build.
"""

import numpy as np
from virtual import D, PLANS, Plan, Cal, Job, Wire, Spin, capture, replay, linear, axis
from session import save_json
import tempfile
from pathlib import Path
from dataclasses import replace
from scipy.optimize import minimize
from profiles import evaluate


def run(xyz, direction, index):
    p = (
        Plan(7, 7, 7, 10.4, 10.4, 3300, 4, 8)
        if direction
        else replace(PLANS["cal"], pairs=4, ref=8)
    )
    c = Cal(direction=direction or 1)
    job = Job(p, c, 1539559, 41, takeup=256 if direction else 0)
    subject = Spin(xyz, job, seed=52134 + index)
    w = Wire(subject)
    with tempfile.TemporaryDirectory() as tmp, w.timing():
        path = Path(tmp) / "full"
        r, d = capture(job, path, "TEST", link=w, covered=True)
        j, kind, stats, arrays = replay(path)
        assert j == job and kind == "emulated" and not stats["flags"] and w.received == p.bytes

    def locate(cal):
        k = arrays["kspace"]
        vol = linear(k, p, cal, n=81, nz=81)
        i, j, h = np.unravel_index(vol.real.argmax(), vol.shape)
        start = np.array([axis(81, p.fov)[h], axis(vol.shape[1], p.fov)[j], axis(81, p.fovz)[i]])

        def fn(z):
            return -(evaluate(z[None], p, cal) @ k.ravel()).real.item()

        result = minimize(fn, start, method="BFGS")
        assert result.success, result
        return result.x

    found = locate(c)
    wrong = locate(replace(c, direction=-direction)) if direction else None
    target = np.array(xyz)
    if not direction:
        target = np.array(
            [(xyz[0] * c.gx + xyz[1] * c.gt) * np.sign(c.gt) / np.hypot(c.gx, c.gt), 0.0, xyz[2]]
        )
    err = np.max(abs(found - target))
    print(xyz, direction, found, err, flush=True)
    assert err < 0.35
    if direction:
        assert np.max(abs(wrong - target)) > 0.65
    return dict(
        orientation=direction,
        frames=stats["frames"],
        echoes=p.echoes,
        ADC_bytes=w.received,
        point_xyz_mm=xyz,
        axes="XYZ" if direction else "T, unused, Z",
        ideal_position_mm=target.tolist(),
        measured_in_simulation_mm=found.tolist(),
        worst_axis_mm=float(err),
        inverted_motor_model_mm=wrong.tolist() if direction else None,
    )


if __name__ == "__main__":
    out = []
    for i, (target, dir) in enumerate(
        [
            ([1.37, 1.63, -1.47], 1),
            ([-1.26, 0.91, 1.65], -1),
            ([0.98, -1.8, -1.06], -1),
            ([-1.3, -1.35, 1.61], 1),
            ([0.86, 1.41, -1.77], 0),
            ([-1.3, -1.7, 1.2], 0),
        ]
    ):
        out.append(run(target, dir, i))
    save_json(
        D.parent / "output/axis-wire.json",
        dict(
            origin="simulation",
            method=__doc__,
            scope="Ideal isolated spins, rectangular ideal rotations, actual plotted windings, no load or field imperfections. Synthetic carrier, 8-bit conversion, command parser, capture and replay. No unknown shape, physical PIO timing or real hardware.",
            results=out,
        ),
    )
