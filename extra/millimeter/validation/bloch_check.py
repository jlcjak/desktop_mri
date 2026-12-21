"""Independent propagation by exponentials of the affine Bloch ODE.
The field samples, pulse schedule, receiver scale and assumed material parameters
are shared with the accelerated calculation. No use of its rotation matrices.
"""

import numpy as np
from scipy.linalg import expm
from scipy.integrate import quad
from functools import lru_cache
import argparse
from forward import OUT, Conditions, spinparams, run, echo, PLANS, Plan, capillaries
from mm_study import save_json, calibrate, scale, assemble, example, target


@lru_cache(maxsize=256)
def integrate(plate, duration):
    p = echo.plates[plate]
    if not duration:
        return 0.0
    I = p["steady_A"]
    rise = p["tau_us"]
    c = p["decay_offset_A"]
    fall = p["fall_tau_us"]

    def up(t):
        return I * (1 - np.exp(-t / rise))

    final = up(duration)

    def down(t):
        return (final + c) * np.exp(-t / fall) - c

    rt = fall * np.log((final + c) / c)
    return 1e-6 * (quad(up, 0.0, duration, epsabs=2e-10)[0] + quad(down, 0.0, rt, epsabs=2e-10)[0])


def direct(lab, sample, p, c, env):
    # All times in seconds inside the propagator.
    df, g, h, phase, b, t1, t2, rx, gain = spinparams(lab, sample, 0.0, p, env)
    w = env.width
    actual = round((lab.centres[1] - env.carrier_error) * 2**32 / 132e6) * 132e6 / 2**32
    u = 0.000001

    def free(us, cycles=0.0):
        a = 2 * np.pi * (delta * us * u + cycles)
        c0 = np.exp(-us * u / t2[i]) * np.cos(a)
        s0 = np.exp(-us * u / t2[i]) * np.sin(a)
        E = np.exp(-us * u / t1[i])
        return np.array(
            [[c0, s0, 0.0, 0.0], [-s0, c0, 0.0, 0.0], [0.0, 0.0, E, 1.0 - E], [0.0, 0.0, 0.0, 1.0]]
        )

    def excitation(us, j):
        theta = np.angle(phase[i]) - j * np.pi / 2
        x, y, z = 2 * np.pi * np.array([b[i] * np.cos(theta), b[i] * np.sin(theta), delta])
        # m cross (2 pi f) and longitudinal recovery.
        M = np.array(
            [
                [-1 / t2[i], z, -y, 0],
                [-z, -1 / t2[i], x, 0],
                [y, -x, -1 / t1[i], 1 / t1[i]],
                [0.0, 0.0, 0.0, 0.0],
            ]
        )
        return expm(M * us * u)

    out = np.zeros((1, p.nr * p.nz + 1, p.echoes), complex)
    for i, delta in enumerate(df):
        start = [excitation(w, 0), excitation(w, 2)]
        refs = [excitation(2 * w, int(q)) for q in "11010010" * 3]
        step = free(700 - w)
        tail = free(
            (p.tr / u + env.tr_offset) - 2 * p.tau - (p.echoes - 1) * 1400 - w / 2,
            (p.tr + env.tr_offset * u) * actual,
        )
        state = np.array([0.0, 0.0, 1.0, 1.0])
        for r, (_, _, _, t, a, _, count, _) in enumerate(p.order(c)):
            before = g[i] * integrate("T", max(-t, 0)) + h[i] * integrate("A", max(-a, 0))
            after = g[i] * integrate("T", max(t, 0)) + h[i] * integrate("A", max(a, 0))
            one = free(p.tau - 1.5 * w, before)
            two = free(p.tau - w, after)
            for _ in range(count):
                for code, k in enumerate([1.0, -1.0]):
                    state = start[code] @ state
                    state = one @ state
                    state = refs[0] @ state
                    state = two @ state
                    for e in range(p.echoes):
                        if e:
                            state = step @ state
                            state = refs[e] @ state
                            state = step @ state
                        out[0, r, e] += k * rx[i] * (state[0] + 1j * state[1]) / (2 * count)
                    state = tail @ state
    return out


def metrics(a, b):
    return dict(
        relative_l2=float(np.linalg.norm(a - b) / np.linalg.norm(b)),
        largest_in_peak_units=float(np.max(abs(a - b)) / np.max(abs(b))),
    )


def check(lab, c, cuda):
    records = []
    for p, env in [
        (Plan(1, 5, 5, 8.0, 8.0, 3300, 4, 8), Conditions()),
        (
            Plan(1, 5, 5, 7.0, 8.0, 3400, 5, 8, tr=0.41),
            Conditions(b1=0.91, carrier_error=600, tscale=1.05, ascale=0.96, tr_offset=0.32),
        ),
        (
            Plan(1, 5, 5, 7.0, 8.0, 3200, 4, 8, tr=0.25),
            Conditions(width=53, b1=0.7, carrier_error=-1266),
        ),
    ]:
        sample = capillaries(length=8.0, axis="x", roll=90)
        z = np.random.default_rng(16).choice(len(sample[0]), size=13, replace=False)
        s = tuple(v[z] for v in sample)
        ref = direct(lab, s, p, c, env)
        cpu = run(lab, s, p, c, env, False)[0]
        row = dict(width=env.width, error_Hz=env.carrier_error, cpu_vs_ode=metrics(cpu, ref))
        assert row["cpu_vs_ode"]["relative_l2"] < 0.01
        if cuda:
            gpu = run(lab, s, p, c, env, True)[0]
            row["gpu_vs_cpu"] = metrics(gpu, cpu)
            assert row["gpu_vs_cpu"]["relative_l2"] < 1.0e-4
        records.append(row)
        print(row, flush=True)
    return records


def convergence(lab, c, cuda):
    cases = {}
    for name, kind in [("detail", "z"), ("volume", "x"), ("volume", "z")]:
        p = PLANS[name]
        sets = [capillaries(length=8.0, **target(kind), fine=f) for f in (False, True)]
        a, sd = run(lab, sets[0], p, c, cuda=cuda)
        b, _ = run(lab, sets[1], p, c, cuda=cuda)
        raw = metrics(a, b)
        k = metrics(assemble(a, p, c), assemble(b, p, c))
        y = [example(v, 0.0 + sd, p, c, kind)[2] for v in (a, b)]
        err = np.max(abs(y[0] - y[1])) / (sd * scale(p))
        row = dict(
            sites=[len(s[0]) for s in sets],
            raw=raw,
            kspace=k,
            largest_profile_change_in_noise_units=float(err),
        )
        cases[name + "-" + kind] = row
        print(name, kind, row, flush=True)
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    cuda = parser.parse_args().cuda
    lab = echo.Laboratory()
    c, _ = calibrate(lab, cuda)
    o = dict(
        method=__doc__,
        origin="simulated",
        propagation=check(lab, c, cuda),
        spatial_quadrature=convergence(lab, c, cuda),
        lattice_max_errors_Hz_HzA_HzA_B1=lab.verify(),
    )
    save_json(OUT / "convergence.json", o)
