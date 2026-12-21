"""Independent read-noise splits on an identical simulated assembly.
Use exact means of phase pairs from the forward calculation for both halves.
Noise is independent. Phase history, systematic errors and drift are shared.
"""

import numpy as np
from mm_study import (
    OUT,
    Plan,
    Cal,
    scale,
    replace,
    json,
    save_json,
    judge,
    evaluate,
    line,
    polarities,
    echo_weights,
    reorder,
)
from profiles import weights
from combine import order_indices


def series(a, sd, p, c, kind, seed=43172, n=256, *, step_order=0):
    base, pos = line(kind, p)
    x = np.arange(-100, 101) * 0.04
    M = evaluate(pos[None] + np.outer(x, base), p, c)
    if step_order:
        if step_order not in (-1, 1) or p.nz == 1 or p.angles == 1:
            raise ValueError("Signed depth test needs a volume")
        loc = np.array([[x, 0.0, z] for z in (-4.0, 4.0) for x in (-2.0, 0.0, 2.0)])
        M = evaluate(loc, p, c)
    mask = polarities(p.echoes) * echo_weights(p)
    times = np.full(a.shape[1], p.pairs)
    times[[0, -1]] = p.ref
    part = [(times + 1) // 2, times // 2]
    gen = np.random.default_rng(seed)
    mean = np.asarray([np.einsum("...k,k->...", a[..., i::2], mask[i::2]) for i in range(2)])
    unit = np.asarray([np.linalg.norm(mask[i::2]) for i in range(2)])[:, None, None]
    ref_sd = sd * np.linalg.norm(mask) / np.sqrt(p.ref)
    noisy_sd = scale(p) * sd
    standard = np.array(
        [scale(replace(p, pairs=int(m[1]), ref=int(m[0]))) * sd for m in part] + [noisy_sd]
    )
    space = weights(p).reshape(p.angles, -1)[:, order_indices(p, c)]
    space = np.column_stack([space, space[:, 0]])
    space[:, [0, -1]] *= 0.5
    assert np.isclose(
        (space**2 * sd**2 / (2 * times) * np.sum(mask**2)).sum(), noisy_sd**2, rtol=1.0e-7, atol=0.0
    )
    part_scale = [unit * sd / np.sqrt(2 * tt) for tt in part]
    records = []
    for f in range(0, n, 32):
        nf = min(n - f, 32)
        sz = (nf, *mean.shape)
        parts = [mean + s * (gen.normal(size=sz) + 1j * gen.normal(size=sz)) for s in part_scale]
        merged = (parts[0] * part[0] + parts[1] * part[1]) / times
        # The sample variance includes between-half sample scatter. Draw the
        # remaining within-half variance from its complex chi-square law.
        variance = (
            gen.chisquare(2 * (times - 2), size=(nf, *space.shape)) * sd**2 * (unit**2).sum() / 2
        )
        variance += abs((parts[0] - parts[1]).sum(axis=1)) ** 2 * part[0] * part[1] / times
        uncertainty = np.sqrt((variance * space**2 / (2 * times * (times - 1))).sum(axis=(1, 2)))
        assert np.isclose(np.mean(uncertainty), noisy_sd, rtol=0.10)
        ok = []
        for i, k in enumerate([*parts, merged]):
            even, odd = k[:, 0], k[:, 1]
            refs = (even + odd)[..., [0, -1]]
            rot = np.exp(-1j * np.angle(refs.mean(axis=-1, keepdims=True)))
            z = reorder(even * rot + (odd * rot).conj(), p, c)
            y = (z.reshape(len(z), -1) @ M.T).real
            if step_order:
                d = (y[:, :3] - y[:, 3:]) * np.array([1.0, -1.0, 1.0]) * step_order
                ok.append(d.min(axis=1) > 3 * np.sqrt(2.0) * uncertainty * standard[i] / noisy_sd)
                continue
            ok.append(
                np.array(
                    [
                        judge(x, v, s * standard[i] / noisy_sd)["pass_line"]
                        for v, s in zip(y, uncertainty)
                    ]
                )
            )
        ref_ok = abs(refs).min(axis=(1, 2)) >= 3 * ref_sd
        records.append(np.stack([*ok, ref_ok], axis=1))
    first, second, full, stable = np.concatenate(records).T
    return dict(
        repeats=n,
        odd=int(first.sum()),
        even=int(second.sum()),
        full=int(full.sum()),
        all_three=int((full & first & second).sum()),
        good_reference_approx=int(stable.sum()),
        all_with_reference_approx=int((full & first & second & stable).sum()),
        seed=seed,
    )


def load_case(key):
    with np.load(OUT / (key + ".npz"), allow_pickle=False) as data:
        meta = json.loads(str(data["metadata"]))
        return (
            data["signals_mV"].astype("D"),
            meta["sigma_single_echo_mV"],
            Plan(**meta["plan"]),
            Cal(**meta["cal"]),
            meta["object"],
        )


if __name__ == "__main__":
    cases = {}
    for key in (
        "scout-z",
        "detail-z",
        "detail-transverse",
        "detail-fixed_gap",
        "detail-fixed_filled",
        "detail-fixed_one",
        "detail-fixed_shift",
        "detail-fixed_water",
        "water-fixed_water",
        "water-fixed_water_gap",
        "plant-fixed_plant",
        "end-x",
        "end-gap",
        "volume-x",
        "volume-y",
        "volume-z",
        "volume-gap",
        "volume-filled",
        "volume-one",
        "volume-tilted",
        "deep-x",
        "deep-y",
        "deep-z",
        "deep-gap",
        "wide-x",
    ):
        a, sd, p, c, kind = load_case(key)
        ans = series(a, sd, p, c, kind)
        cases[key] = ans
        print(key, ans["full"], ans["all_three"], ans["all_with_reference_approx"], flush=True)
    save_json(
        OUT / "repeat.json",
        dict(
            origin="simulated",
            model=__doc__,
            limitations="Known line. Includes mean-variance sampling, independent phase fits, approximate full reference amplitude check. Assumes fixed mean response in both splits. No drift, common-mode, frequency estimate, jitter or transfer errors. See wire results for a separate byte-level check.",
            cases=cases,
        ),
    )
