"""Use surveyed location contrasts to test the simulated leaf. Never use these
coordinates in reconstruction. Split tests describe model repeats only."""

from simulate import D, read, C, outline, surface, np, json, assemble, linear, echo_weights
from encoding import polarities
from profiles import evaluate
from combine import reorder


def lines(p, s):
    # For 3D sample the centre layer at the assigned feature depth. For a face
    # projection use native leaf X and Z, with no numerical shear correction.
    def path(x, z, level):
        t, b = surface(x, z)[:2]
        y = 0 * x if p.angles == 1 else (t + b) / 2 + level * (t - b) / 2
        return s * np.stack([x, y, z], axis=-1)

    z = np.arange(-2.0, 2.01, 0.5)
    x = outline(z)[0]
    tests = [[path(x + v, z, -0.022) for v in (0, -1.5, 1.5)]]
    # Two interior branch pairs. Use sites at least 1.4 mm off the central
    # ridge of the original, in the same 8 mm square as the cut section.
    for i, base in [(2, -1.54), (3, 1.51)]:
        for sign in (-1, 1):
            # For the last pair on one side, a long flank would leave the
            # 8 mm section. Use a shorter common support for that branch.
            a = np.linspace(1.40, 1.82 if (i == 3 and sign < 0) else 2.50, 6)
            z = base + (0.36 + 0.043 * i) * a + 0.075 * a * a + (0.45 if sign < 0 else 0)
            x = outline(z)[0] + sign * a
            # Keep both flanks inside the central section even near the tip.
            # Displace along a unit normal to the branch (approximate tangent).
            norm = (0.36 + 0.043 * i) + 0.15 * a
            dx = -sign * norm / np.sqrt(1 + norm**2)
            dz = 1 / np.sqrt(1 + norm**2)
            tests.append([path(x + dx * v, z + dz * v, 0.11) for v in (0, -0.96, 0.96)])
    for row in tests:
        for q in row:
            assert np.max(np.abs(q[:, [0, 2]])) / s < 4.0
    return tests


def calc(name, count=256, noise_multiplier=1.0, seed=911730):
    p, a, k, j = read(name)
    sd = j["single_echo_sd_mV"] * noise_multiplier
    s = j["geometry_scale"]
    T = lines(p, s)
    A = np.stack([[evaluate(q, p, C).mean(axis=0) for q in t] for t in T])
    R = A.copy()
    R[:, 1:] = A[:, 0:1] - A[:, 1:]
    # 3-sigma floor on the feature and both individual flank differences,
    # including spatial noise covariance and unequal reference repetition.
    w = polarities(p.echoes) * echo_weights(p)

    def uncertainties(pairs, nref):
        m = np.full(p.shape, pairs)
        m[:, p.nz // 2, p.nr // 2] = 2 * nref
        return np.sqrt((abs(R) ** 2 / (2 * m.ravel())).sum(axis=2)) * np.linalg.norm(w) * sd

    sigma = uncertainties(p.pairs, p.ref)
    samples = np.full(a.shape[1], p.pairs)
    samples[[0, -1]] = p.ref
    reps = np.stack([(samples + 1) // 2, samples // 2])
    ratios = np.array([uncertainties(q[1], q[0]) / sigma for q in reps])
    true = np.stack([a[..., i::2] @ w[i::2] for i in [0, 1]])
    dev = (
        np.array([np.linalg.norm(w[i::2]) for i in [0, 1]])[None, None, :, None, None]
        * sd
        / np.sqrt(2 * reps[:, None, None, None, :])
    )

    def score(signal, extra=1.0):
        return (signal.reshape(len(signal), -1) @ R.reshape(-1, R.shape[-1]).T).real.reshape(
            len(signal), len(R), 3
        ) / (sigma * extra)

    def grid(q):
        e, o = q[:, 0], q[:, 1]
        r = np.exp(-1j * np.angle((e + o)[..., [0, -1]].mean(axis=-1, keepdims=True)))
        return reorder(e * r + (o * r).conj(), p, C)

    assert np.allclose(grid(true[None])[0], assemble(a, p, C), atol=2e-6)
    rng = np.random.default_rng(seed)
    out = []
    for f in range(0, count, 16):
        sz = (2, min(count - f, 16), *true.shape)
        parts = true + dev * (rng.normal(size=sz) + 1j * rng.normal(size=sz))
        scores = [score(grid((parts * reps[:, None, None, None, :]).sum(axis=0) / samples))] + [
            score(grid(piece), r) for piece, r in zip(parts, ratios)
        ]
        out.append(np.stack(scores, axis=1))
    v = np.concatenate(out)
    criteria = (v >= 3).all(axis=3)
    split = criteria.all(axis=1)

    def stats(x):
        return dict(
            mid=int(x[:, 0].sum()),
            branch=x[:, 1:].sum(axis=0).tolist(),
            at_least_two_branches=int((x[:, 1:].sum(axis=1) >= 2).sum()),
            four_branches=int(x[:, 1:].all(axis=1).sum()),
            all_five=int(x.all(axis=1).sum()),
        )

    return dict(
        case=name,
        runs=count,
        seed=seed,
        read_noise_factor=noise_multiplier,
        full=stats(criteria[:, 0]),
        split=stats(split),
        mean_in_sigma=v[:, 0].mean(axis=0).tolist(),
        noise_SD_check=v[:, 0].std(axis=0).tolist(),
        example_in_sigma=score(k[None])[0].tolist(),
    )


def compare(name):
    p, a, _, j = read(name)
    _, b, _, h = read(name + "-fine")
    std = j["signed_noise_mV"]
    error = linear(assemble(a, p, C) - assemble(b, p, C), p, C, 81, 121).real
    return dict(
        original_sites=j["positions"],
        refined_sites=h["positions"],
        max_over_noise=float(abs(error).max() / std),
        rms_over_noise=float(error.std() / std),
    )


if __name__ == "__main__":
    items = ["section", "patch", "face", "face-long", "face-deep", "full", "small", "section3d"]
    cases = [
        base + suffix
        for base in items
        for suffix in ("", "-null", "-muted", "-stem")
        if (D / (base + suffix + ".npz")).exists()
    ]
    results = {}
    for name in cases + ["small-face", "small-slices", "small-volume"]:
        record = calc(name)
        results[name] = record
        print(
            name,
            record["full"]["mid"],
            record["split"]["mid"],
            record["full"]["branch"],
            record["split"]["branch"],
            flush=True,
        )
    for name in items:
        results[name + "-double"] = calc(name, noise_multiplier=2.0, seed=74321)
    out = dict(
        assumption="Synthetic leaf, one simulated magnet pack. Score only. No tissue or scanner measurement.",
        results=results,
        convergence={
            n: compare(n)
            for n in ("face", "face-null", "small", "full", "section")
            if (D / (n + "-fine.npz")).exists()
        },
    )
    (D / "scores.json").write_text(json.dumps(out, indent=2) + "\n")
