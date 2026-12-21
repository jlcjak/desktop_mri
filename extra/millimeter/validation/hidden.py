"""Unknown contents of sixteen channels at known locations. Entirely synthetic.
Independent source bits are supplied only to the signal generator and final comparison.
"""

from mm_study import (
    OUT,
    PLANS,
    asdict,
    assemble,
    calibrate,
    capillaries,
    echo,
    evaluate,
    json,
    linear,
    noise,
    np,
    replace,
    run,
    save_json,
    scale,
)
from pattern import sites, read, classify
import argparse

DEMO = ["1111", "1000", "1110", "1000"]


def rack(
    cells,
    misalignment=(0.0, 0.0, 0.0),
    twist=0.0,
    pitch=2.0,
    material="oil",
    axis="x",
    length=8.0,
    centre=0.0,
):
    """Row 0 at positive z, column 0 at negative y. All tubes present, some fully dry.
    For the alternate volume test, switch to tubes along z with rows along y.
    """
    loc = sites(pitch)[:, [0, 2]]
    choose = np.asarray(cells, dtype=int).reshape(16)
    assert np.all((choose == 0) | (choose == 1)) and choose.sum() > 0
    off = (centre, *misalignment[1:]) if axis == "x" else (*misalignment[:2], centre)
    return capillaries(
        centres=loc[choose > 0],
        axis=axis,
        roll=twist,
        shift=tuple(
            np.array(off)
            + np.eye(3)[0 if axis == "x" else 2] * misalignment[0 if axis == "x" else 2]
        ),
        length=length,
        diameter=1.0,
        material=material,
    )


def bits(grid):
    return np.array([int(a) for row in grid for a in row])


def generate(lab, p, c, cuda, **kw):
    # Linear magnetization superposition applies to disconnected noninteracting
    # voxels only. No liquid susceptibility, motion, receive compression or MT.
    masks = np.eye(16, dtype=int)
    bases = []
    for mask in masks:
        sample = rack(mask, **kw)
        a, sd = run(lab, sample, p, c, cuda=cuda)
        bases.append(a)
    A = np.stack(bases)
    test = bits(DEMO)
    check, _ = run(lab, rack(test, **kw), p, c, cuda=cuda)
    error = float(np.max(abs(np.einsum("i,ihje->hje", test, A) - check)))
    assert error < 3e-5
    return A, sd, error


def random_trials(A, sd, p, c, seed=854037, n=512, survey=None):
    gen = np.random.default_rng(seed)
    bits = gen.integers(0, 2, (n * 2, 16))
    masks = bits[(bits.sum(axis=1) >= 3) & (bits.sum(axis=1) <= 15)][:n]
    assert len(masks) == n
    pair = np.full((1, 1, p.nr * p.nz + 1, 1), p.pairs)
    pair[:, :, [0, -1]] = p.ref
    pos = sites(**(survey or {}))
    M = evaluate(pos, p, c)
    nominal = scale(p) * sd
    records = []
    for j in range(0, n, 32):
        group = masks[j : j + 32]
        mag = np.einsum("ki,ihje->khje", group, A, optimize=True)
        a = [
            mag
            + sd / np.sqrt(2 * tt) * (gen.normal(size=mag.shape) + 1j * gen.normal(size=mag.shape))
            for tt in ((pair + 1) // 2, pair // 2)
        ]
        both = (a[0] * ((pair + 1) // 2) + a[1] * (pair // 2)) / pair
        decisions = []
        for i, k in enumerate([both, *a]):
            y = (assemble(k, p, c).reshape(len(k), -1) @ M.T).real
            dev = (
                nominal
                if not i
                else scale(replace(p, pairs=(p.pairs + 2 - i) // 2, ref=(p.ref + 2 - i) // 2)) * sd
            )
            decision, _ = classify(y, dev)
            decisions.append(decision)
        main = decisions[0]
        all3 = np.where(np.all(np.stack(decisions) == main, axis=0), main, -1)
        records.append(dict(main=main, final=all3))

    def score(key):
        calls = np.concatenate([q[key] for q in records])
        wrong = (calls != -1) & (calls != masks)
        return dict(
            entire_correct=int((calls == masks).all(axis=1).sum()),
            fully_decoded=int((calls != -1).all(axis=1).sum()),
            incorrect_with_no_warning=int(((calls != -1).all(axis=1) & wrong.any(axis=1)).sum()),
            cells_correct=int((calls == masks).sum()),
            cells_unresolved=int((calls < 0).sum()),
            cells_wrong=int(wrong.sum()),
        )

    return dict(
        total=n,
        seed=seed,
        distinct=len(np.unique(masks, axis=0)),
        unrestricted=score("main"),
        split_consensus=score("final"),
        cell_total=n * 16,
    )


def example_data(A, sd, p, c, name):
    target = bits(DEMO)
    a = np.einsum("i,ihje->hje", target, A)
    k = assemble(noise(a, sd, p, 626), p, c)
    image = linear(k, p, c, 121, 121)[:, 0, :]
    check = read(k, p, c, scale(p) * sd)
    info = dict(
        origin="simulated",
        source="Four by four, sequence fixed before reconstruction",
        truth=target.reshape(4, 4).tolist(),
        decoded=check,
        plan=asdict(p),
        cal=asdict(c),
        seed=626,
    )
    np.savez_compressed(
        OUT / ("pattern-" + name + ".npz"),
        kspace=k,
        metadata=json.dumps(info),
        signed=image.real.astype("f"),
    )
    return info


def main(cuda):
    lab = echo.Laboratory()
    c, _ = calibrate(lab, cuda)
    results = dict(
        method=__doc__,
        conditions="Shared field, exact known rack in nominal case. Bernoulli contents, redraw fewer than three or all 16. No reference, drift or transfer veto. Exact theoretical standard error. Interleaved splits have the same expected magnetization. No readjustment of classifier parameters between scenarios. Physical calibration and absence of leakage or air bubbles unproven.",
        data={},
    )
    for name in ["scout", "detail"]:
        p = PLANS[name]
        for variant, kw in [
            ("nominal", {}),
            ("misplaced", dict(misalignment=(0.08, 0.18, -0.21), twist=3.0, pitch=2.03)),
        ]:
            A, sd, error = generate(lab, p, c, cuda, **kw)
            out = dict(geometry=kw, max_difference_mV=error)
            if variant == "nominal":
                out["example"] = example_data(A, sd, p, c, name)
            for factor in (1.0, 1.5, 2.0, 4.0):
                out[str(factor)] = random_trials(A, sd * factor, p, c)
                if variant == "misplaced":
                    template = {"pitch": 2.02, "offset": (0.15, -0.17), "twist": 2.6}
                    out["survey"] = template
                    out["surveyed " + str(factor)] = random_trials(
                        A, sd * factor, p, c, survey=template
                    )
                print(
                    name,
                    variant,
                    factor,
                    [
                        out[k]["split_consensus"]["entire_correct"]
                        for k in (str(factor), "surveyed " + str(factor))
                        if k in out
                    ],
                    flush=True,
                )
            results["data"][name + "-" + variant] = out
    save_json(OUT / "patterns.json", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    main(parser.parse_args().cuda)
