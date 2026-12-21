"""Can a separate reference column support recognition of compact 1 mm features?
A physical column is in the image and is never subtracted or used in the inverse.
All runs synthetic. No confinement, susceptibility or material joint model.
"""

from mm_study import (
    OUT,
    PLANS,
    argparse,
    asdict,
    calibrate,
    capillaries,
    echo,
    echo_weights,
    example,
    json,
    metrics,
    np,
    replace,
    run,
    save_json,
    scale,
)
from repeat import series
from depth import beads
from combine import references
from forward import liquid


def samples():
    # Keep the entire length and the separate tube away from the test line.
    # Reference position chosen for separation and containment in the 10.4 mm field.
    reference = capillaries([(0.0, 3.2)], length=8.0, diameter=2.0)
    out = {}
    for kind, centres in [
        ("three", (-2.0, 0.0, 2.0)),
        ("missing", (-2.0, 2.0)),
        ("single", (0.0,)),
    ]:
        out[kind] = beads(centres)
    out["reference"] = reference
    return out


def cube_set(width=1.0):
    x, w = np.polynomial.legendre.leggauss(7)
    grid = np.stack(np.meshgrid(x, x, x, indexing="ij"), axis=-1).reshape(-1, 3) * width / 2
    v = np.einsum("i,j,k->ijk", w, w, w).ravel() * (width / 2) ** 3 * 0.001
    assert np.isclose(v.sum(), width**3 * 0.001)
    return liquid(np.vstack([grid + [x, 0, 0] for x in (-2.0, 0.0, 2.0)]), np.tile(v, 3), "oil")


def test(lab, p, name, c, cuda, base, save=True):
    ref, sd = run(lab, base["reference"], p, c, cuda=cuda)
    a = {}
    for kind, sample in [*base.items(), ("cubes", cube_set())]:
        if kind != "reference":
            b, _ = run(lab, sample, p, c, cuda=cuda)
            signal = b + ref
        else:
            signal = ref
        k, x, y, example_info = example(signal, sd, p, c, "x")
        draws = series(signal, sd, p, c, "x", seed=71109, n=256)
        ratios = (
            abs(references(signal, p)) * np.sqrt(p.ref) / (np.linalg.norm(echo_weights(p)) * sd)
        )
        h = dict(
            origin="simulated",
            plan=asdict(p),
            cal=asdict(c),
            kind=kind,
            example=example_info,
            clean_reference_snr=[float(t) for t in np.percentile(ratios, [0, 50, 100])],
            noise_mV=scale(p) * sd,
            single_echo_mV=sd,
            test=draws,
            metrics=metrics(p, c),
        )
        if save and kind in ("three", "missing", "cubes"):
            np.savez_compressed(
                OUT / (name + "-local-" + kind + ".npz"),
                metadata=json.dumps(h),
                kspace=k,
                signals_mV=signal.astype("F"),
                distance=x,
                profile=y,
            )
        a[kind] = h
        print(
            name,
            kind,
            round(ratios.min(), 2),
            draws["full"],
            draws["all_with_reference_approx"],
            example_info["score"]["pass_line"],
            flush=True,
        )
    return a


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    cuda = parser.parse_args().cuda
    lab = echo.Laboratory()
    c, _ = calibrate(lab, cuda)
    s = samples()
    out = dict(
        method=__doc__,
        conditions="Shared 2 mm diameter by 8 mm long reference at (0,3.2). The features are spherical except in cubes. All features have a width of 1 mm. Central line only. Volume and deep are implemented. The long exposure is a time-budget calculation, not a recommended unattended acquisition.",
        cases={},
    )
    for name, p in [
        ("volume", PLANS["volume"]),
        ("deep", PLANS["deep"]),
        ("long", replace(PLANS["deep"], angles=27, pairs=14)),
    ]:
        out["cases"][name] = test(lab, p, name, c, cuda, s)
    save_json(OUT / "localized.json", out)
