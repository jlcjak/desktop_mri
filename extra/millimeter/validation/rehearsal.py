"""Run a complete offline commissioning rehearsal with twelve distinct directories.
Uses the parser, shot scheduler and motion checks, idealized ADC waveforms around
Bloch-predicted mean centres, a dry and a liquid pilot and a separately simulated calibration.
The purpose is checking the protocol. No real USB, sensor, board or power supply.
"""

from virtual import Job, Predicted, Wire, capture, tempfile
from mm_study import (
    Cal,
    OUT,
    PLANS,
    POSITIONS,
    Path,
    argparse,
    capillaries,
    echo,
    json,
    np,
    run,
    save_json,
    target,
    time,
)
from calibrate import from_paths
from mm import main
from contextlib import redirect_stdout
import io
import csv


def rehearse(tmp, cuda):
    lab = echo.Laboratory()
    hz = round(lab.centres[1] - 155)
    p = PLANS["detail"]
    counter = 16801
    jobs = []
    start = time.time()
    with tempfile.TemporaryDirectory(dir=tmp) as top:
        folder = Path(top)

        def take(name, plan, cal, sample=None, n=0):
            nonlocal counter
            j = Job(plan, cal, hz, 41, pilot=n)
            if sample:
                data, sd = run(lab, sample, plan, cal, cuda=cuda)
                if n:
                    data = data[:, :1]
            else:
                sd = jobs[-1]["sd"]
                data = np.zeros((1, 1, plan.echoes), complex)
            w = Wire(Predicted(data, j, sd, counter))
            with w.timing():
                stats, arrays = capture(j, folder / name, "SYNTHETIC", covered=True, link=w)
            assert w.received == j.frames * 147840 and not w.so.virtual_armed()
            jobs.append(
                dict(
                    name=name,
                    seed=counter,
                    sd=sd,
                    frames=j.frames,
                    raw_bytes=j.size,
                    quality_flags=stats["flags"],
                )
            )
            print(name, stats["flags"], round(time.time() - start, 1), flush=True)
            counter += 1

        with (folder / "placements.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(("run", "y_mm", "z_mm"))
            for k, (y, z) in enumerate(POSITIONS):
                name = f"cal{k + 1}"
                s = capillaries([0], length=8.0, diameter=2.0, shift=(0, y, z), axis="x")
                take(name, PLANS["cal"], Cal(), s)
                writer.writerow((name, y, z))
        fit = from_paths(folder / "placements.csv")
        c = Cal(**fit["cal"])
        take("dry", p, c, n=256)
        take("liquid", p, c, capillaries(length=8.0, **target("z")), 256)
        take("full", p, c, capillaries(length=8.0, **target("z")))
        take("reload", p, c, capillaries(length=8.0, axis="x", roll=91.0, shift=(0.0, 0.07, -0.09)))
        take("missing", p, c, capillaries(length=8.0, **target("fixed_gap")))
        take("uniform", p, c, capillaries(length=8.0, **target("fixed_filled")))
        result = OUT / "rehearsal.json"
        with redirect_stdout(io.StringIO()):
            code = main(
                [
                    "qualify",
                    *[str(folder / f) for f in ["full", "reload", "missing", "uniform"]],
                    "--placements",
                    str(folder / "placements.csv"),
                    "--blank",
                    str(folder / "dry"),
                    "--liquid",
                    str(folder / "liquid"),
                    "--axis",
                    "Z",
                    "--out",
                    str(folder / "score.json"),
                ]
            )
            v = main(["verify", str(folder / "full"), "--out", str(folder / "review")])
        o = json.loads((folder / "score.json").read_text())
        verify = folder / "review"
        assert (verify / "linear.npz").is_file() and (verify / "image.png").is_file()
        assert "Emulation only" in (verify / "view.html").read_text()
        assert o["origin"] == "emulated" and not o["physical_release"]
        o.update(
            method=__doc__,
            test_jobs=jobs,
            score_exit=code,
            verify_exit=v,
            total_frames=sum(t["frames"] for t in jobs),
            total_raw_bytes=sum(t["raw_bytes"] for t in jobs),
        )
        save_json(result, o)
        print(o["total_frames"], o["hold_reasons"], code, v, time.time() - start)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    parser.add_argument("--temp", type=Path)
    opt = parser.parse_args()
    rehearse(opt.temp, opt.cuda)
