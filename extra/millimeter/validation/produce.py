"""Illustrative, unmeasured vegetable cross sections. Sensitivity examples only."""

from mm_study import (
    OUT,
    PLANS,
    argparse,
    asdict,
    assemble,
    calibrate,
    echo,
    json,
    linear,
    noise,
    np,
    run,
    save_json,
    scale,
)
from forward import liquid


def pepper(material, cavity=True, axis="x", pitch=0.15):
    # Tapered cross-section with three lobes, one fleshy internal rib and a
    # roughly 1.3 mm wall. A useful real sample needs independent measurement.
    q = np.arange(-30, 31) * pitch
    u, v, l = np.meshgrid(q, q, q, indexing="ij")
    a = np.arctan2(v, u)
    r = np.hypot(u, v)
    outer = 3.68 + 0.21 * np.sin(3 * a + 0.06 * l) + 0.025 * l
    shell = (r < outer) & (abs(l) < 3.95)
    core = r < outer - 1.30
    rib = (v > 0.24) & (abs(u - 0.20 + 0.02 * l) < 0.54 + 0.05 * v)
    inside = shell & (~core | rib) if cavity else shell
    xyz = np.column_stack([x[inside] for x in ((l, u, v) if axis == "x" else (u, v, l))])
    return liquid(xyz, np.full(len(xyz), pitch**3 * 0.001), material)


def run_example(lab, c, cuda):
    p = PLANS["plant"]
    out = dict(
        assumption="An invented tapered piece 7–8 mm across, wall 1.3 mm and one roughly 1 mm rib. No measurements or natural-variation model. Assumed liquid density relative to water, T1 and T2 in seconds. Display uses the ordinary stationary acquisition, no tuning for this shape.",
        origin="simulated",
        cases={},
    )
    for key, mat, cavity in [
        ("pepper", (0.76, 0.8, 0.055), True),
        ("filled", (0.76, 0.8, 0.055), False),
        ("short", (0.64, 1.3, 0.021), True),
    ]:
        obj = pepper(mat, cavity)
        a, sd = run(lab, obj, p, c, cuda=cuda)
        k = assemble(noise(a, sd, p, 626), p, c)
        image = linear(k, p, c, 151, 151)[:, 0, :]
        s = scale(p) * sd
        h = dict(
            origin="simulated",
            geometry=out["assumption"],
            material=mat,
            cavity=cavity,
            seed=626,
            plan=asdict(p),
            cal=asdict(c),
            noise_mV=s,
            single_echo_mV=sd,
            example_peak_over_noise=float(image.real.max() / s),
        )
        out["cases"][key] = h
        np.savez_compressed(
            OUT / ("produce-" + key + ".npz"),
            signed=image.real.astype("f"),
            metadata=json.dumps(h),
            kspace=k,
            signals_mV=a.astype("F"),
        )
        print(key, len(obj[0]), h["example_peak_over_noise"], flush=True)
    save_json(OUT / "produce.json", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    cuda = parser.parse_args().cuda
    lab = echo.Laboratory()
    c, _ = calibrate(lab, cuda)
    run_example(lab, c, cuda)
