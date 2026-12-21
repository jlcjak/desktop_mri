"""CPU parser and replay, GPU per-shot signals and mechanical stop model.
The axial offsets are 3 mm or zero. The same geometry is never passed to the image
reconstruction or scoring code. Each view starts equilibrated after the rest.
A deliberately changing frequency and gain are held fixed within each view.
No physical electronics, motor, serial port, phase noise or amplifier recovery.
"""

import argparse, json, time, tempfile
import io
from contextlib import redirect_stdout
from pathlib import Path
from dataclasses import asdict
import numpy as np
from raw_pattern import envelopes, Envelope, Timed, KNOTS
from virtual import Job, capture
from mm_study import Conditions, PLANS, OUT, capillaries, echo, calibrate, save_json
from forward import chain
from depth import stepped
from mm import main


def run(name, folder):
    start = time.perf_counter()
    p = PLANS["slices"]
    lab = echo.Laboratory()
    c, _ = calibrate(lab, True)
    job = Job(p, c, round(lab.centres[1] - 155), 41, takeup=256)
    positions = p.pulses(c)[2]
    pose = json.loads((OUT / "indexing.json").read_text())["modes"]["volume"]["poses"]
    assert np.array_equal([a[0] for a in pose], positions[1:])
    angle = positions * 2 * np.pi / c.steps + np.deg2rad([0.0] + [a[3] for a in pose])
    sample = capillaries(length=8.0) if name == "flat" else stepped(name == "reversed")
    seed = {"forward": 239827, "reversed": 767954, "flat": 837102}[name]
    schedule = np.array(
        [
            (r, z, i)
            for h, z, r, _, _, _, n, _ in p.order(c)
            if h == 0
            for _ in range(n)
            for i in range(2)
        ],
        "i4",
    )
    assert len(schedule) * p.angles == job.frames
    latency = np.random.default_rng(seed).integers(0, 1201, size=job.frames)
    latency[0] = 0
    tr_delay = np.diff(latency.reshape(p.angles, -1), axis=1)
    actual = round(job.hz * 2**32 / 132e6) * 132e6 / 2**32
    sd = chain(lab.centres[1])["adc_rms_mV_50us"] * np.sqrt(50.0 / 240.0)
    waves = []
    motion = []
    for h, theta in enumerate(angle):
        fraction = h / (p.angles - 1)
        env = Conditions(
            carrier_error=lab.centres[1] - actual - 541.5 * fraction,
            b1=1.0 - 0.015 * fraction,
            tscale=1.0 - 0.005 * fraction,
            ascale=1.0 - 0.005 * fraction,
        )
        u = 0
        for offset in range(0, len(sample[0]), 8192):
            s = tuple(w[offset : offset + 8192] for w in sample)
            u += envelopes(lab, s, p, c, job, env, schedule, np.r_[tr_delay[h], 0], actual, theta)
        waves.append(u.astype("F"))
        motion.append(
            dict(
                command=int(positions[h]),
                simulated_angle_deg=float(np.rad2deg(theta)),
                conditions=asdict(env),
            )
        )
    w = Timed(Envelope(job, np.concatenate(waves), sd, seed + 1, 0.10), latency[1:])

    def progress(frame, total, h, pos):
        if frame % len(schedule) == 0:
            print(name, h + 1, frame, total, round(time.perf_counter() - start), flush=True)

    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        base = Path(tmp) / "rehearsal"
        with w.timing():
            stats, arrays = capture(job, base, "SYNTHETIC", covered=True, link=w, progress=progress)
        assert not w.so.virtual_armed() and w.received == p.bytes
        assert w.so.get_steps() == positions[-1] + job.takeup
        assert np.allclose(
            stats["frame_interval_q05_50_95_max_s"],
            np.percentile(p.tr + tr_delay * 1.0e-6, [5, 50, 95, 100]),
        )
        meta = json.loads((base / "run.json").read_text())
        with redirect_stdout(io.StringIO()):
            code = main(["depth-check", str(base), "--out", str(base / "order.json")])
            check = main(["check", str(base), "--axis", "X", "--out", str(base / "triplet.json")])
        order = json.loads((base / "order.json").read_text())
        line = json.loads((base / "triplet.json").read_text())
        assert order["origin"] == line["origin"] == meta["origin"] == "emulated"
        output = OUT / ("depth-wire-" + name)
        save_json(
            output.with_suffix(".json"),
            dict(
                origin=meta["origin"],
                input_condition=name,
                method=__doc__,
                job=asdict(job),
                steps=motion,
                linear_drift_Hz=-541.5,
                gain_end=0.985,
                gradient_end=0.995,
                latency_uniform_us=[0, 1200],
                interpolation_nodes=KNOTS,
                seed=seed,
                random_phase_1473_Hz_interference_mV=0.1,
                sigma_single_window_mV=float(sd),
                raw_sha256=meta["hashes"]["wire.bin"],
                raw_bytes=job.size,
                frames=job.frames,
                quality=stats,
                depth=order,
                triplet=line,
                depth_exit=code,
                check_exit=check,
            ),
        )
        np.savez_compressed(
            output.with_suffix(".npz"),
            **{k: arrays[k] for k in ("kspace", "odd", "even", "pair_mean_variance")},
            origin=meta["origin"],
        )
        print(
            name,
            order["agreement"],
            [v["order"] for v in order["profiles"].values()],
            line["pass_all"],
            code,
            check,
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("condition", choices=("forward", "reversed", "flat"))
    parser.add_argument("--temp", type=Path)
    opt = parser.parse_args()
    run(opt.condition, opt.temp)
