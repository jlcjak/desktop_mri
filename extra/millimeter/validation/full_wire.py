"""One complete offline walk through each meter of the data path. Uses temporary storage."""

from virtual import (
    D,
    Job,
    PLANS,
    Path,
    Predicted,
    Wire,
    axis,
    capture,
    linear,
    np,
    replay,
    session,
    tempfile,
)
from forward import capillaries, run, echo
from profiles import scale, judge
from dataclasses import asdict
import time
import json
from analysis_mm import triplet_check
from mm_study import calibrate

OUT = D.parent / "output"


def full(lab, name="volume", cuda=False, path=None, seed=265):
    p = PLANS[name]
    c, calibration = calibrate(lab, cuda)
    j = Job(p, c, round(lab.centres[1] - 155), 41, takeup=256 if p.angles > 1 else 0)
    print(f"{name} {j.frames} frames, {j.size} bytes", flush=True)
    spec = capillaries(
        length=8.0, roll=90 if p.angles == 1 else 0, axis="x" if p.angles == 1 else "z"
    )
    a, sd = run(lab, spec, p, c, cuda=cuda)
    w = Wire(Predicted(a, j, sd, seed))
    t0 = time.time()

    def notify(n, total, h, pos):
        if h > notify.last:
            print(
                "view",
                h,
                "step",
                pos,
                "frames",
                n,
                "/",
                total,
                round(time.time() - t0, 1),
                flush=True,
            )
            notify.last = h

    notify.last = -1
    with tempfile.TemporaryDirectory(dir=path) as tmp, w.timing():
        root = Path(tmp) / "model"
        stats, data = capture(j, root, "SYNTHETIC", covered=True, link=w, progress=notify)
        assert w.so.virtual_armed() == 0 and w.closed and w.received == p.bytes
        print("Replaying verified raw frames", flush=True)
        notify.last = -1
        job, origin, meta, arrays = replay(root, notify)
        assert origin == "emulated" and job == j and stats == meta
        im = linear(arrays["kspace"], p, c, n=105, nz=145 if p.nz > 1 and p.angles > 1 else 105)
        view = im[len(im) // 2] if p.angles > 1 else im[:, 0, :]
        line = (view[len(view) // 2] if p.angles > 1 else view[:, view.shape[1] // 2]).real
        x = axis(len(line), p.fov)
        from profiles import weights

        var = arrays["pair_mean_variance"]
        k = np.zeros(p.shape)
        for h, z, r, _, _, _, _, role in p.order(c):
            if role == "begin":
                q = 0
            k[h, z, r] = var[h, q] if role != "end" else 0.25 * (var[h, 0] + var[h, q])
            q += 1
        sigma = float(np.sqrt((k * weights(p) ** 2).sum()))
        result = dict(
            model="Numerical RF echo centres plus a synthetic constant-amplitude 22 MS/s carrier in each 280 us window, deterministic transfer timing. No physical ADC or port. Includes idle time and phase cycling. Raw stream discarded after replay.",
            seed=seed,
            scan=name,
            frames=j.frames,
            ADC_bytes=p.bytes,
            raw_bytes=j.size,
            shot_pairs=int(j.frames / 2),
            origin=origin,
            output_hold=True,
            decoded_and_replayed=True,
            arm_commands=w.log.count(b"ARM COVERED"),
            motor_moves=sum(v.startswith(b"MOVE ") for v in w.log),
            motor_half_steps=w.so.get_steps(),
            nominal_noise_mV=float(sd * scale(p)),
            scatter_mV=sigma,
            reference_quality=stats,
            job=asdict(j),
            metric=judge(x, line, sigma),
            raw_sha256=json.loads((root / "run.json").read_text())["hashes"]["wire.bin"],
        )
        result["split"] = triplet_check(arrays, p, c, "Z" if p.angles == 1 else "X")
        result["calibration"] = calibration
        assert np.isclose(sigma, result["split"]["scores"]["full"]["estimated_noise_mV"])
        print("split", result["split"]["pass_all"], flush=True)
        save = OUT / ("wire-" + name)
        session.save_json(save.with_suffix(".json"), result)
        np.savez_compressed(save.with_suffix(".npz"), **arrays, image=view, origin=origin)
        print(result["metric"], "elapsed", time.time() - t0, flush=True)
        return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preset", choices=PLANS, default="scout", nargs="?")
    parser.add_argument("--temp", type=Path)
    parser.add_argument("--cuda", action="store_true")
    a = parser.parse_args()
    full(echo.Laboratory(), a.preset, a.cuda, a.temp)
