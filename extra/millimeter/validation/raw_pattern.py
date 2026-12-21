"""Detailed ADC replay. Synthetic signals only. This test needs a CUDA GPU.
Propagate every shot separately, retain the affine terms of the RF rotations,
include slight timing jitter and evaluate off-centre precession throughout each
window. Real output circuitry, ADC pipeline and linked power are not emulated.
"""

from pathlib import Path
import numpy as np
from virtual import Wire, D, Job, capture, replay, carriers, V_PER_COUNT_MV
from mm_study import (
    Conditions,
    OUT,
    PLANS,
    argparse,
    asdict,
    calibrate,
    capillaries,
    echo,
    json,
    replace,
    run,
    save_json,
    target,
    time,
)
from hidden import rack, bits, DEMO
from forward import maps, spinparams
from pattern import classify_array
from analysis_mm import triplet_check
import tempfile

KNOTS = 15
knots = 140 * np.cos((np.arange(KNOTS) + 0.5) * np.pi / KNOTS)


def envelopes(lab, sample, p, c, job, env, schedule, extra, actual, angle=0.0):
    import cupy as cp

    n = len(sample[0])
    # Do not apply a sinc attenuation here. Integrate the sampled envelope in the actual demodulator.
    env = replace(env, span=1)
    param, table, obs, _ = maps(lab, sample, angle, p, c, env, full=True)
    b, *_, t1, t2, rx, gain = spinparams(lab, sample, angle, p, env)
    obs = obs.reshape(n, 4, p.echoes) / np.sinc(b[:, None, None] * 1e-6)
    mod = np.exp((-1.0 / t2 - 2j * np.pi * b)[:, None] * knots[None, :] * 1.0e-6)
    out = cp.empty((len(extra), n * 3), dtype="f")
    impl = cp.RawKernel((D / "spins.cpp").read_text(), "shots", options=("--std=c++17",))
    rates = np.column_stack([b, 1 / t1, 1 / t2]).astype("f")
    rot = np.exp(-2j * np.pi * actual * extra * 1.0e-6).astype("F")
    impl(
        ((n + 127) // 128,),
        (128,),
        tuple(np.int32(x) for x in [p.nr, p.nz, len(extra), n])
        + tuple(
            cp.asarray(x)
            for x in (schedule, param, table, rates, (extra * 1.0e-6).astype("f"), rot)
        )
        + (out,),
    )
    R = obs[:, :, :, None] * mod[:, None, None, :]
    offset = R[:, 3].sum(axis=0)
    wave = R[:, :3].reshape(3 * n, -1)
    val = out @ cp.asarray(wave.real, "f") + 1j * (out @ cp.asarray(wave.imag, "f"))
    return cp.asnumpy(val.reshape(len(extra), p.echoes, KNOTS)) + offset


def simulate(lab, job, sample, extra):
    p, c = job.plan, job.cal
    scheduled = np.array(
        [(r, z, i) for h, z, r, _, _, _, n, _ in p.order(c) for _ in range(n) for i in range(2)],
        dtype="i4",
    )
    assert len(scheduled) == job.frames
    hz = round(job.hz * 2**32 / 132e6) * 132e6 / 2**32
    env = Conditions(carrier_error=lab.centres[1] - hz)
    result = 0
    for start in range(0, len(sample[0]), 8192):
        part = tuple(v[start : start + 8192] for v in sample)
        result += envelopes(lab, part, p, c, job, env, scheduled, extra, hz)
        print("sites", start, "/", len(sample[0]), flush=True)
    nominal, sd = run(lab, sample, p, c, env, cuda=True)
    return result, sd, nominal, env


class Envelope:
    def __init__(self, job, values, sd, seed, disturb_mV=0.0):
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.waves = values
        self.schedule = [
            (t, a, i, pos + job.takeup)
            for h, j, r, t, a, pos, n, _ in job.points()
            for _ in range(n)
            for i in (0, 2)
        ]
        self.counts = sd * np.sqrt(240 * 22 / 2) / V_PER_COUNT_MV
        self.disturb = disturb_mV / V_PER_COUNT_MV
        t = (np.arange(6160) - 2.5) / 22.0 + 0.0015 - 140
        # Interpolation from cosine nodes on the closed interval. No extrapolation near either edge.
        u = np.clip(t, -140.0, 140.0)[:, None]
        C = (
            (-1.0) ** np.arange(KNOTS)
            * np.sin((np.arange(KNOTS) + 0.5) * np.pi / KNOTS)
            / (u - knots)
        )
        self.I = np.ascontiguousarray((C / C.sum(1, keepdims=True)).T, "f")
        self.co, self.si = carriers(
            round(job.hz * 2**32 / 132e6), 256 + 2 * job.plan.tau, job.plan.echoes
        )
        # One out-of-bin interferer. The carrier has arbitrary phase between triggers.
        u = t[None, :] + np.arange(job.plan.echoes)[:, None] * 1400
        self.nuisance = ((self.co + 1j * self.si) * np.exp(2j * np.pi * 1473.0 * u * 1e-6)).astype(
            "F"
        )

    def __call__(self, s, pos, frame):
        assert self.schedule[frame] == (s.t, s.a, s.phase, pos)
        mag = (self.waves[frame] * np.exp(0.629j) / V_PER_COUNT_MV).astype("F")
        a = mag.real @ self.I
        b = mag.imag @ self.I
        v = self.rng.standard_normal(a.shape, dtype="f") * self.counts + 127.2
        v += a * self.co + b * self.si
        if self.disturb:
            ph = self.rng.uniform(-np.pi, np.pi)
            v += self.nuisance.real * (self.disturb * np.cos(ph)) + self.nuisance.imag * (
                self.disturb * np.sin(ph)
            )
        return np.rint(v).clip(0, 255).astype("u1").tobytes()


class Timed(Wire):
    def __init__(self, signal, extra):
        super().__init__(signal)
        self.extra = extra

    def write(self, buf):
        if buf.startswith(b"TRAIN ") and self.so.get_frames() > 0:
            self.t += int(self.extra[self.so.get_frames() - 1])
        return super().write(buf)


def study(tmp, source, seed=83658, interference=0.10):
    t0 = time.time()
    lab = echo.Laboratory()
    c, _ = calibrate(lab, True)
    p = PLANS["detail"]
    job = Job(p, c, round(lab.centres[1] - 155), 41)
    assert p.angles == 1
    latency = np.random.default_rng(seed).integers(0, 1201, size=job.frames)
    latency[0] = 0
    # Recorder sets its next deadline just before writing. Successive launch
    # latencies subtract, giving both shorter and longer start intervals.
    extra = np.diff(np.r_[latency, latency[-1]])
    if source == "pattern":
        s = rack(bits(DEMO), misalignment=(0.08, 0.18, -0.21), twist=3.0, pitch=2.03)
    else:
        s = capillaries(length=8.0, **target("z" if source == "three" else "fixed_gap"))
    envs, sd, main, env = simulate(lab, job, s, extra)
    print("Waveforms in", time.time() - t0, flush=True)

    def progress(frame, total, *_):
        if frame % 1024 == 0:
            print(frame, total, round(time.time() - t0, 1), flush=True)

    body = Envelope(job, envs, sd, seed + 1, interference)
    w = Timed(body, latency[1:])
    with tempfile.TemporaryDirectory(dir=tmp) as path, w.timing():
        root = Path(path) / "detailed"
        r, data = capture(job, root, "SYNTHETIC", covered=True, link=w, progress=progress)
        j, kind, info, arrays = replay(root, progress)
        assert j == job and info == r and kind == "emulated" and not w.so.virtual_armed()
        assert w.received == p.bytes and not r["flags"]
        meta = json.loads((root / "run.json").read_text())
    expected = p.tr + extra[:-1] * 1.0e-6
    assert np.allclose(
        info["frame_interval_q05_50_95_max_s"], np.percentile(expected, [5, 50, 95, 100])
    )
    assert abs(info["mean_interval_s"] - expected.mean()) < 1.0e-10
    summary = dict(
        sensor_model=__doc__,
        extra_us="Independent uniform 0 to 1200 us command latency after initial shot. Differences of adjacent latencies perturb the shot intervals.",
        interpolation_nodes=KNOTS,
        seed=seed,
        amplitude_of_random_phase_1473_Hz_interferer_mV=interference,
        origin=kind,
        raw_sha256=meta["hashes"]["wire.bin"],
        raw_bytes=job.size,
        frames=job.frames,
        verified_fields=info,
        job=asdict(j),
        voltage_quadrature_sigma_mV=sd,
    )
    if source == "pattern":
        summary["surveyed"] = classify_array(
            arrays, p, c, pitch=2.02, offset=(0.15, -0.17), twist=2.6
        )
        summary["uncorrected"] = classify_array(arrays, p, c)
        summary["truth"] = bits(DEMO).reshape(4, 4).tolist()
        print("pattern", summary["surveyed"]["grid"], summary["uncorrected"]["grid"], flush=True)
    else:
        summary["split"] = triplet_check(arrays, p, c, "Z")
        print("triplet", summary["split"]["pass_all"])
    save_json(OUT / ("raw-" + source + ".json"), summary)
    np.savez_compressed(OUT / ("raw-" + source + ".npz"), **arrays, nominal=main, origin=kind)
    print(source, round(time.time() - t0, 2), "seconds", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=["pattern", "three", "missing"])
    parser.add_argument("--temp", type=Path)
    opt = parser.parse_args()
    study(opt.temp, opt.source)
