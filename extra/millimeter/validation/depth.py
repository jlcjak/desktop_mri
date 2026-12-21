"""Shape and feature controls for signed volume recovery. Simulated only."""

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
    linear,
    noise,
    np,
    polarities,
    reorder,
    run,
    save_json,
    scale,
    trials,
)
from forward import liquid
from scipy.special import roots_legendre


def stack(items):
    return tuple(np.concatenate(t, axis=0) for t in zip(*items))


def stepped(reverse=False):
    """Three identical 8 mm liquid cylinders. Centre tube 3 mm closer to cap.
    The two outer tubes meet the test line, separated across X.
    """
    s = 1 if not reverse else -1
    return stack(
        [
            capillaries([x], length=8.0, shift=(0.0, 0.0, s * (1.5 if x == 0 else -1.5)))
            for x in (-2.0, 0.0, 2.0)
        ]
    )


def beads(centres=(-2.0, 0.0, 2.0), d=1.0):
    """Isolated spheres of liquid, diameter d. A stress test for a 3D pointlike feature."""
    z, w = roots_legendre(12)
    z = z * d / 2
    r, v = roots_legendre(6)
    r = (r + 1) * d / 4
    a = np.arange(20) * np.pi / 10
    R, T, Z = np.meshgrid(r, a, z, indexing="ij")
    q = np.sqrt(1.0 - (2 * Z / d) ** 2)
    vol = R * q * q * (w[None, None, :] * d / 2) * (v[:, None, None] * d / 4) * np.pi / 10 * 0.001
    assert np.isclose(vol.sum(), np.pi * d**3 / 6000.0)
    xyz = np.column_stack(((R * q * np.cos(T)).ravel(), (R * q * np.sin(T)).ravel(), Z.ravel()))
    return liquid(
        np.vstack([xyz + [x, 0.0, 0.0] for x in centres]), np.tile(vol.ravel(), len(centres)), "oil"
    )


def test(a, sd, p, c, seed=75910, n=256):
    # Compare independently defined samples at +4 and -4 mm, with the whole
    # encoding range in use. No information about the object enters reconstruction.
    locations = np.array([[x, 0, z] for z in (-4.0, 0.0, 4.0) for x in (-2.0, 0.0, 2.0)])
    M = evaluate(locations, p, c)
    space = scale(p) * sd
    gen = np.random.default_rng(seed)
    q = np.full(a.shape[1], p.pairs)
    q[[0, -1]] = p.ref
    stdev = sd / np.sqrt(2 * q)
    w = echo_weights(p) * polarities(p.echoes)
    results = []
    stable = []
    for start in range(0, n, 32):
        pieces = []
        for i in [0, 1]:
            avg = np.einsum("hje,e->hj", a[..., i::2], w[i::2])
            sigma = stdev * np.linalg.norm(w[i::2])
            z = (min(n - start, 32), *avg.shape)
            pieces.append(avg + sigma * (gen.normal(size=z) + 1j * gen.normal(size=z)))
        u, v = pieces
        refs = (u + v)[..., [0, -1]]
        stable.extend(
            (np.min(abs(refs), axis=(1, 2)) >= 3 * sd * np.linalg.norm(w) / np.sqrt(p.ref)).tolist()
        )
        r = np.exp(-1j * np.angle(refs.mean(axis=-1, keepdims=True)))
        k = reorder(u * r + (v * r).conj(), p, c)
        y = (k.reshape(len(k), -1) @ M.T).real.reshape(len(k), 3, 3)
        results.extend(y / space)
    scores = np.array(results)
    stable = np.array(stable)
    dif = scores[:, 0] - scores[:, 2]
    infer = lambda sign: np.min(sign * dif * [1, -1, 1], axis=1) > 3 * np.sqrt(2.0)
    return dict(
        seed=seed,
        n=n,
        locations_mm=locations.tolist(),
        avg_over_noise=np.mean(scores, axis=0).tolist(),
        stable_references_estimate=int(stable.sum()),
        forward=int((infer(1) & stable).sum()),
        reversed=int((infer(-1) & stable).sum()),
        difference_test="At each known x compare z = -4 with +4 mm. All three differences must exceed three times sqrt(2) times the linear standard error with the corresponding signs. Approximate, no correction for correlated image noise. No search.",
    )


def store(name, specimen, lab, c, cuda, kind, test_depth=True):
    p = PLANS[name]
    a, sd = run(lab, specimen, p, c, cuda=cuda)
    k = assemble(noise(a, sd, p, 626), p, c)
    image = linear(k, p, c, n=105, nz=145)
    h = dict(
        origin="simulated",
        plan=asdict(p),
        cal=asdict(c),
        seed=626,
        kind=kind,
        test=test(a, sd, p, c) if test_depth else trials(a, sd, p, c, "x", seed=855164),
        noise_mV=scale(p) * sd,
        single_echo_mV=sd,
    )
    np.savez_compressed(
        OUT / (name + "-" + kind + ".npz"),
        signed=image.real.astype("f"),
        metadata=json.dumps(h),
        kspace=k,
        signals_mV=a.astype("F"),
    )
    return h


def main(cuda):
    lab = echo.Laboratory()
    c, _ = calibrate(lab, cuda)
    obj = dict(method=__doc__, cases={})
    for name in ["volume", "deep"]:
        for kind, sample in [
            ("step", stepped()),
            ("step-reversed", stepped(True)),
            ("spheres", beads()),
            ("large-spheres", beads(d=1.5)),
        ]:
            h = store(name, sample, lab, c, cuda, kind, kind.startswith("step"))
            obj["cases"][name + "-" + kind] = h
            print(
                name,
                kind,
                [
                    h["test"].get(t)
                    for t in ("forward", "reversed", "separated", "pass_and_reference")
                ],
                flush=True,
            )
        a = np.load(OUT / (name + "-x.npz"))
        m = json.loads(str(a["metadata"]))
        flat = test(a["signals_mV"].astype("D"), m["sigma_single_echo_mV"], PLANS[name], c)
        obj["cases"][name + "-flat"] = flat
        print(name, "flat", flat["forward"], flat["reversed"], flush=True)
    save_json(OUT / "depth.json", obj)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    main(parser.parse_args().cuda)
