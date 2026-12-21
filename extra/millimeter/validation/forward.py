"""Synthetic multi-echo measurements. All distances in mm, all delay entries in us.
This module is never imported by the device driver or reconstruction.
"""

from pathlib import Path
import math
import sys
import ctypes as ct
import subprocess
import tempfile
import functools
from dataclasses import dataclass
import numpy as np

D = Path(__file__).resolve().parent
MM = D.parent
sys.path[:0] = [str(MM / "host"), str(MM.parent / "engineering"), str(MM.parent / "console")]
from encoding import Plan as Plan, PLANS as PLANS, Cal, SPACING, PHASE, SPAN
import echo
from plate import area
from radio import chain
from magnet import GAMMA, geometry, dipoles, perturbations as perturbations

OUT = MM / "output"


@dataclass(frozen=True)
class Conditions:
    # Shifts in the lab frame. A synthetic magnet set, never fitted to a result.
    rough: bool = True
    carrier_error: float = 155.0
    width: int = 41
    b1: float = 1.0
    tscale: float = 1.0
    ascale: float = 1.0
    roll_deg: float = 0.0
    motor_error: float = 0.0
    y_mm: float = -0.26
    z_mm: float = 0.15
    span: int = SPAN
    residual: bool = True
    tr_offset: float = 0.0
    rf_scale: float = 0.94
    tip_us: int = 0
    rf_relax: bool = True
    reset: bool = True

    @staticmethod
    def ideal():
        return Conditions(rough=False, carrier_error=0.0, y_mm=0.0, z_mm=0.0)


def capillaries(
    centres=(-2.0, 0.0, 2.0),
    length=10.0,
    diameter=1.0,
    axis="z",
    roll=0.0,
    tilt=0.0,
    shift=(0.0, 0.0, 0.0),
    fine=False,
    material="oil",
    pitch=None,
):
    """Liquid in straight tubes. No proton signal from the fluoropolymer.
    Quadrature over complete circular cross sections and over their length.
    """
    n, t, nz = (6, 24, 80) if fine else (4, 12, 44)
    if pitch:
        nz = math.ceil(length / pitch)
    x, w = np.polynomial.legendre.leggauss(n)
    r, a, z = np.meshgrid(
        (x + 1) * diameter / 4,
        np.arange(t) * (2 * np.pi / t),
        length * ((np.arange(nz) + 0.5) / nz - 0.5),
        indexing="ij",
    )
    weights = r * w[:, None, None] * diameter / 4 * length / nz * (2 * np.pi / t) * 0.001
    pos = []
    for p in centres:
        u, v = (p, 0.0) if np.isscalar(p) else p
        x = r * np.cos(a) + u
        y = r * np.sin(a) + v
        # The line joining centres is along x for an end view, along y for a fixed side view.
        h = math.radians(roll)
        q = math.radians(tilt)
        x, y = np.cos(h) * x - np.sin(h) * y, np.sin(h) * x + np.cos(h) * y
        x, z1 = np.cos(q) * x - np.sin(q) * z, np.sin(q) * x + np.cos(q) * z
        point = {"z": (x, y, z1), "x": (z1, x, y), "y": (x, z1, y)}[axis]
        pos.append(np.stack(point, axis=-1).reshape(-1, 3))
    pts = np.vstack(pos) + np.asarray(shift)
    volume = np.tile(weights.ravel(), len(pos))
    assert np.isclose(volume.sum(), len(pos) * np.pi * (diameter * 0.5) ** 2 * length * 0.001)
    return liquid(pts, volume, material)


def liquid(pts, v, material):
    # Effective, approximate pools suggested by published 2 MHz relaxation.
    # No measured properties for the actual liquid or 1.54 MHz instrument.
    if material == "oil":
        parts = [(0.925 / 3, 0.041, 0.040), (0.925 * 2 / 3, 0.152, 0.140)]
    elif material == "water":
        parts = [(1.0, 3.0, 0.35)]
    else:
        parts = [material]
    return (
        np.tile(pts, (len(parts), 1)),
        np.concatenate([v * p[0] for p in parts]),
        np.repeat([p[1] for p in parts], len(v)),
        np.repeat([p[2] for p in parts], len(v)),
    )


def fill_lattice(lab, pack):
    """Replace only the main field error. Reuse the physical gradient and RF maps."""
    import copy

    other = copy.copy(lab)
    q = np.indices(lab.shape).reshape(3, -1).T + lab.low
    p, _, m = geometry()
    exact = echo.cubes(q)
    other.f = lab.f.copy()
    other.f[1] = (
        np.linalg.norm(exact + dipoles(*pack, q) - dipoles(p, m, q), axis=1).reshape(lab.shape)
        * GAMMA
    )
    other.centres = other.f[(slice(None), *tuple(-lab.low))]
    return other


def rotation(pos, plan, c, cond):
    motor = np.load(echo.out / "movement.npz")
    last = np.r_[np.flatnonzero(np.diff(motor["on"]) > 0), len(motor["on"]) - 1]
    u = np.r_[0, motor["half_steps"][last]]
    v = np.r_[0, motor["barrel"][last] - motor["barrel"][0]]
    nominal = 2 * np.pi * pos / c.steps
    q = np.interp(pos, u, v) if cond.rough else nominal
    return c.direction * (q + np.deg2rad(cond.motor_error) * np.sin(nominal * 3)) + np.deg2rad(
        cond.roll_deg
    )


def spinparams(lab, sample, angle, plan, env):
    pts, mass, t1, t2 = sample
    x = echo.rotate_lab(pts, angle, False)
    x += np.array(
        [
            0.055 * np.sin(2 * angle) * env.rough,
            env.y_mm + 0.045 * np.cos(angle) * env.rough,
            env.z_mm,
        ]
    )
    f, t, b, rf = lab.evaluate(x, env.rough)
    gain = chain(lab.centres[int(env.rough)])
    df = f - lab.centres[int(env.rough)] + env.carrier_error
    f1 = abs(rf) * 0.25e6 / gain["t90_us"] * env.b1
    rx = mass * rf.conj() * np.sinc(df * env.span * 1e-6) * gain["adc_mVpeak_ml"] * env.rf_scale
    return df, t * env.tscale, b * env.ascale, rf, f1, t1, t2, rx, gain


def rotation_matrix(f1, delta, width, phase):
    n = len(f1)
    z = np.zeros((n, 4, 4))
    z[:, :3, :3] = np.asarray(echo.pulse(f1, delta, width, phase)).transpose(2, 0, 1)
    z[:, 3, 3] = 1
    return z


def relax(dt, t1, t2, df, coherent=True):
    assert dt > 0
    d = dt * 1.0e-6
    m = np.exp((-1.0 / t2 - 2j * np.pi * df) * d) * coherent
    z = np.zeros((len(df), 4, 4))
    z[:, 0, 0] = z[:, 1, 1] = m.real
    z[:, 0, 1] = -m.imag
    z[:, 1, 0] = m.imag
    z[:, 2, 2] = np.exp(-d / t1)
    z[:, 2, 3] = 1.0 - z[:, 2, 2]
    z[:, 3, 3] = 1.0
    return z


def maps(lab, sample, angle, plan, cal, env, pattern=None, full=False):
    df, bt, ba, rf, f1, t1, t2, rx, gain = spinparams(lab, sample, angle, plan, env)
    w = env.width
    tip = env.tip_us or w
    phi = np.angle(rf)

    def pulse(duration, angle):
        R = rotation_matrix(f1, df, duration, angle)
        if not env.rf_relax:
            return R
        # Symmetric relaxation splitting around a rectangular finite RF pulse.
        half = relax(duration * 0.5, t1, t2, np.zeros_like(df))
        return half @ R @ half

    ph = PHASE if pattern is None else pattern
    trigger = [pulse(tip, phi + j * np.pi) for j in (0, 1)]
    refs = {j: pulse(2 * w, phi - j * np.pi / 2) for j in set(ph)}
    between = relax(SPACING * 0.5 - w, t1, t2, df)
    steps = {j: between @ r @ between for j, r in refs.items()}
    mat = np.broadcast_to(np.eye(4), (len(df), 4, 4))
    fields = []
    for j in range(plan.echoes):
        if j:
            mat = steps[ph[j]] @ mat
        fields.append(
            rx[:, None] * (mat[:, 0, :] + 1j * mat[:, 1, :])
            if full
            else rx[:, None] * (mat[:, 0, :3] + 1j * mat[:, 1, :3])
        )
    dead = plan.tr * 1e6 + env.tr_offset - 2 * plan.tau - (plan.echoes - 1) * SPACING - 0.5 * tip
    end = relax(dead, t1, t2, df, env.residual) @ mat
    if env.reset:
        # The DDS restarts on every USB shot. Include carrier advance between
        # shots, not just the offset of each spin in the rotating frame.
        carrier = lab.centres[int(env.rough)] - env.carrier_error
        step = round(carrier * 2**32 / 132e6)
        carrier = step * 132e6 / 2**32
        advance = -2j * np.pi * carrier * (plan.tr + env.tr_offset * 1e-6)
        m = (end[:, 0, :] + 1j * end[:, 1, :]) * np.exp(advance)
        end[:, 0, :] = m.real
        end[:, 1, :] = m.imag
    d1 = (plan.tau - w - 0.5 * tip) * 1e-6
    d2 = (plan.tau - w) * 1e-6
    record = np.column_stack(
        [r[:, :3, :].reshape(len(df), 12) for r in (*trigger, refs[ph[0]], end)]
        + [np.exp(-d1 / t1), np.exp(-d2 / t1)]
    )
    t, a, _ = plan.pulses(cal)

    def phases(ks, field, key, delay):
        A = area(ks, echo.plates[key]) * 1e-6
        arg = field[:, None, None] * np.maximum(np.stack((-A, A), 1), 0.0)
        # Zero applied field belongs to either leg, intrinsic phase is counted once.
        return np.exp(-2j * np.pi * arg + delay)

    table = np.concatenate(
        (
            phases(t, bt, "T", (-2j * np.pi * df - 1 / t2)[:, None, None] * np.array([d1, d2])),
            phases(a, ba, "A", 0.0),
        ),
        axis=1,
    )
    return (
        np.ascontiguousarray(record, "f"),
        np.ascontiguousarray(table, "F"),
        np.stack(fields, -1).reshape(-1, plan.echoes),
        gain,
    )


@functools.lru_cache(maxsize=1)
def cpu():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "spins.so"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-Wall",
                "-O3",
                "-march=native",
                "-fPIC",
                "-fopenmp",
                "-shared",
                str(D / "spins.cpp"),
                "-o",
                str(path),
            ],
            check=True,
        )
        s = ct.CDLL(str(path)).evolve
    s.argtypes = [ct.c_int] * 4 + [ct.c_void_p] * 4
    s.restype = None
    return s


@functools.lru_cache(maxsize=1)
def gpu():
    import cupy as cp

    return cp.RawKernel((D / "spins.cpp").read_text(), "evolve", options=("--std=c++17",))


def act(plan, jobs, record, table, observe, cuda=False):
    n = len(record)
    shape = (len(jobs), n * 3)
    if cuda:
        import cupy as cp

        buf = cp.empty(shape, dtype="f")
        gpu()(
            ((n + 127) // 128,),
            (128,),
            tuple(np.int32(a) for a in (plan.nr, plan.nz, len(jobs), n))
            + (cp.asarray(jobs), cp.asarray(record), cp.asarray(table), buf),
        )
        # Sum over the ensemble. Output is the phase difference divided by two.
        a = cp.asarray(observe, dtype="F")
        return cp.asnumpy(buf @ a.real + 1j * (buf @ a.imag))
    out = np.empty(shape, dtype="f")
    cpu()(plan.nr, plan.nz, len(jobs), n, *[a.ctypes.data for a in (jobs, record, table, out)])
    return out @ observe.real + 1j * (out @ observe.imag)


def run(lab, sample, plan, c=Cal(), env=Conditions(), cuda=False, pattern=None):
    tx, az, pos = plan.pulses(c)
    jobs = np.ascontiguousarray(
        [(i, j, n) for h, j, i, t, a, p, n, role in plan.order(c) if h == 0], dtype=np.int32
    )
    per = []
    for angle in rotation(pos, plan, c, env):
        v = 0
        for start in range(0, len(sample[0]), 32768):
            pts = tuple(x[start : start + 32768] for x in sample)
            record, table, obs, gain = maps(lab, pts, angle, plan, c, env, pattern)
            v = v + act(plan, jobs, record, table, obs, cuda)
        per.append(v)
    sig = gain["adc_rms_mV_50us"] * np.sqrt(50 / env.span)
    return np.array(per), float(sig)


def noise(data, sigma, plan, seed=626, scale=1.0):
    rng = np.random.default_rng(seed)
    q = np.full(data.shape[1], plan.pairs)
    q[[0, -1]] = plan.ref
    stdev = sigma * scale / np.sqrt(2 * q)
    return data + stdev[None, :, None] * (
        rng.normal(size=data.shape) + 1j * rng.normal(size=data.shape)
    )
