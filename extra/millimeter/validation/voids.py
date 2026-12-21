"""Alternative test using one sealed oil cell around 1 mm nonmetallic rods.
Dark columns represent completely displaced oil. The surrounding liquid is
a real part of each synthetic acquisition, never a subtracted reference scan.
"""

from mm_study import (
    OUT,
    PLANS,
    argparse,
    asdict,
    assemble,
    calibrate,
    capillaries,
    echo,
    echo_weights,
    evaluate,
    json,
    noise,
    np,
    polarities,
    reorder,
    replace,
    run,
    save_json,
    scale,
)
from forward import liquid


def filled(axis, diameter=7.6, length=8.0, material="oil", dense=1):
    r, w = np.polynomial.legendre.leggauss(15 * dense)
    r = (r + 1) * diameter / 4
    a = np.arange(80 * dense) * 2 * np.pi / (80 * dense)
    z = (np.arange(44 * dense) + 0.5) * length / (44 * dense) - length / 2
    R, T, Z = np.meshgrid(r, a, z, indexing="ij")
    vol = (
        R
        * w[:, None, None]
        * diameter
        / 4
        * (2 * np.pi / (80 * dense))
        * length
        / (44 * dense)
        * 0.001
    )
    assert np.isclose(vol.sum(), np.pi * diameter**2 / 4 * length * 0.001)
    loc = (R * np.cos(T), R * np.sin(T), Z)
    if axis == "x":
        loc = (loc[2], loc[1], loc[0])
    x = np.stack(loc, axis=-1).reshape(-1, 3)
    return liquid(x, vol.reshape(-1), material)


from profiles import dark_score as score


def challenge(a, sd, p, c, n=256, seed=619283):
    gen = np.random.default_rng(seed)
    q = np.full(a.shape[1], p.pairs)
    q[[0, -1]] = p.ref
    pos = np.array([0, 0, 1.0]) if p.angles == 1 else np.array([1.0, 0.0, 0.0])
    M = evaluate(np.outer(np.arange(-2, 3), pos), p, c)
    nominal = scale(p) * sd
    samples = []
    hits = []
    u = polarities(p.echoes) * echo_weights(p)
    mean = np.asarray([np.einsum("hje,e->hj", a[..., i::2], u[i::2]) for i in [0, 1]])
    dev = sd * np.array([np.linalg.norm(u[i::2]) for i in [0, 1]])[:, None, None]
    for start in range(0, n, 16):
        sz = (min(16, n - start), *mean.shape)
        parts = [
            mean + dev * (gen.normal(size=sz) + 1j * gen.normal(size=sz)) / np.sqrt(2 * t)
            for t in ((q + 1) // 2, q // 2)
        ]
        both = (parts[0] * ((q + 1) // 2) + parts[1] * (q // 2)) / q
        hit = []
        for i, k in enumerate([both, *parts]):
            even, odd = k[:, 0], k[:, 1]
            r = (even + odd)[..., [0, -1]]
            rot = np.exp(-1j * np.angle(r.mean(axis=-1, keepdims=True)))
            P = reorder(even * rot + (odd * rot).conj(), p, c)
            y = (P.reshape(len(P), -1) @ M.T).real
            err = (
                nominal
                if not i
                else scale(replace(p, pairs=(p.pairs + 2 - i) // 2, ref=(p.ref + 2 - i) // 2)) * sd
            )
            hit.append(score(y, err))
            if not i:
                samples.extend(y / err)
                hit.append(abs(r).min(axis=(1, 2)) >= 3 * sd * np.linalg.norm(u) / np.sqrt(p.ref))
        hits.append(np.stack(hit, axis=1))
    hits = np.vstack(hits)
    return dict(
        seed=seed,
        n=n,
        passed_full=int(hits[:, 0].sum()),
        clear_reference=int(hits[:, 1].sum()),
        all_three_with_reference=int(hits.all(axis=1).sum()),
        mean_in_noise_units=np.mean(samples, axis=0).tolist(),
    )


def study(lab, c, cuda):
    out = dict(
        assumption=__doc__,
        origin="simulated",
        test="Check a signed line at five surveyed locations from -2 to +2 mm. Each of the two oil locations must exceed 5 sigma and its two neighbouring rod locations by at least 3 sqrt(2) sigma. Rod signals below 75 percent of adjacent oil signal. Fixed location test specific to the setup.",
        cases={},
    )
    for name in ["detail", "end", "volume", "deep"]:
        p = PLANS[name]
        direction = "x" if p.angles == 1 else "z"
        a0, sd = run(lab, filled(direction), p, c, cuda=cuda)
        for key, centres, rel in [
            ("rods", [-2.0, 0.0, 2.0], 1.0),
            ("missing", [-2.0, 2.0], 1.0),
            ("weak", [-2.0, 0.0, 2.0], 0.65),
            ("blank", [], 0.0),
        ]:
            a = a0
            if centres:
                # Affine solutions add under independent-spin assumptions.
                holes = capillaries(
                    centres, length=8.0, roll=90 if direction == "x" else 0.0, axis=direction
                )
                b, _ = run(lab, holes, p, c, cuda=cuda)
                a = a0 - rel * b
            result = challenge(a, sd, p, c)
            k = assemble(noise(a, sd, p, 626), p, c)
            h = dict(
                origin="simulated",
                plan=asdict(p),
                cal=asdict(c),
                noise_mV=scale(p) * sd,
                single_echo_mV=sd,
                test=result,
                rod_centres_mm=centres,
                oil_displacement=rel,
                seed=626,
            )
            if name in ("detail", "end", "deep") and key != "weak":
                np.savez_compressed(
                    OUT / (name + "-void-" + key + ".npz"),
                    metadata=json.dumps(h),
                    kspace=k,
                    signals_mV=a.astype("F"),
                )
            print(
                name,
                key,
                result["passed_full"],
                result["all_three_with_reference"],
                np.round(result["mean_in_noise_units"], 1),
                flush=True,
            )
            out["cases"][name + "-" + key] = h
    save_json(OUT / "voids.json", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    cuda = parser.parse_args().cuda
    lab = echo.Laboratory()
    c, _ = calibrate(lab, cuda)
    study(lab, c, cuda)
