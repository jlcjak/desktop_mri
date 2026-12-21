#!/usr/bin/env python3
"""mm-2 command line. All commands except probe and scan are offline."""

from __future__ import annotations
from pathlib import Path
import sys
import json
import argparse
from dataclasses import replace
import numpy as np
from encoding import Plan, PLANS, Cal
from train import InstrumentError
from session import Job, capture, replay
from export_view import write_run
from survey import read as read_survey
from analysis_mm import step_check
from calibrate import from_paths
from analysis_mm import overview, probe_check, triplet_check, render, standard_error

OUT = Path(__file__).resolve().parents[1] / "output"


def pretty(x):
    print(json.dumps(x, indent=2, allow_nan=False))


def parser():
    opts = argparse.ArgumentParser(description=__doc__)
    sub = opts.add_subparsers(dest="task", required=True)
    sub.add_parser("list", help="show scan times, fields and raw storage offline")
    for key in ("plan", "probe", "scan"):
        q = sub.add_parser(
            key,
            help={
                "plan": "check a preset offline",
                "probe": "powered, stationary zero-gradient check",
                "scan": "powered scan, optional motion depending on the preset",
            }[key],
        )
        q.add_argument("preset", choices=PLANS)
        q.add_argument("--cal", type=Path, help="measured calibration from the calibrate command")
        q.add_argument("--tr", type=float, help="shot start interval in seconds")
        q.add_argument("--steps", type=float, help="measured forward half steps per revolution")
        q.add_argument(
            "--direction",
            type=int,
            choices=[-1, 1],
            help="measured motor direction seen from the cap",
        )
        if key == "plan":
            continue
        q.add_argument("--out", type=Path, required=True, help="new output directory")
        q.add_argument("--port", required=True)
        q.add_argument(
            "--covered",
            action="store_true",
            required=True,
            help="attest that guard and retention checks passed",
        )
        q.add_argument("--hz", type=int, required=True, help="measured carrier frequency in Hz")
        q.add_argument(
            "--width", type=int, required=True, help="measured 90 degree pulse in us, 20 to 60"
        )
        if key == "probe":
            q.add_argument(
                "--pairs",
                type=int,
                required=True,
                help="4 to 1024, at least 16 for paired comparison",
            )
            q.add_argument("--echoes", type=int, choices=(1, 4, 8, 16, 24), required=True)
        else:
            q.add_argument(
                "--takeup",
                type=int,
                help="initial forward steps, 256 for angular presets unless overridden",
            )
            q.add_argument("--period", type=int, default=2700, help="cruise period in microseconds")
    q = sub.add_parser("pilot-check", help="compare a recorded empty and wet pilot, measure timing")
    q.add_argument("blank", type=Path)
    q.add_argument("wet", type=Path)
    q = sub.add_parser("calibrate", help="fit scale and offset from measured positions")
    q.add_argument("csv", type=Path)
    q.add_argument("--out", type=Path, required=True)
    q = sub.add_parser(
        "verify", help="replay raw records and optionally export signed linear planes"
    )
    q.add_argument("folder", type=Path)
    q.add_argument("--out", type=Path)
    q = sub.add_parser("check", help="score a known three-channel phantom in a verified raw run")
    q.add_argument("folder", type=Path)
    q.add_argument("--out", required=True, type=Path)
    line = q
    q = sub.add_parser("survey", help="check independent optical measurements of the 1 mm sample")
    q.add_argument("csv", type=Path)
    q = sub.add_parser(
        "depth-check", help="test a 3 mm offset of three liquid channels at two depths"
    )
    q.add_argument("folder", type=Path)
    q.add_argument("--out", type=Path, required=True)
    q = sub.add_parser(
        "qualify", help="offline comparison of two positive scans, controls, probes and calibration"
    )
    q.add_argument(
        "scans", nargs=4, metavar="RUN", type=Path, help="first, reload, missing middle, uniform"
    )
    q.add_argument(
        "--placements", type=Path, required=True, help="independent calibration placements CSV"
    )
    q.add_argument("--blank", type=Path, required=True, help="empty holder pilot")
    q.add_argument("--liquid", type=Path, required=True, help="positive specimen pilot")
    q.add_argument("--out", type=Path, required=True)
    for option in (line, q):
        option.add_argument("--axis", choices=("T", "X", "Y", "Z"), required=True)
        option.add_argument(
            "--offset", nargs=3, type=float, default=(0.0, 0.0, 0.0), metavar=("X_OR_T", "Y", "Z")
        )
        option.add_argument(
            "--dark",
            action="store_true",
            help="test three dark rods in an oil cell instead of three bright channels",
        )
        group = option.add_mutually_exclusive_group()
        group.add_argument("--centres", nargs=3, type=float, default=(-2.0, 0.0, 2.0))
        group.add_argument(
            "--survey", type=Path, help="edge-survey.csv from independent optical measurements"
        )
    q = sub.add_parser("pattern", help="read a blind 4 × 4 channel test from a fixed projection")
    q.add_argument("folder", type=Path)
    q.add_argument("--out", required=True, type=Path)
    q.add_argument(
        "--twist", type=float, default=0.0, help="surveyed tilt of each row in T-Z, degrees"
    )
    q.add_argument("--pitch", type=float, default=2.0)
    q.add_argument("--offset", nargs=2, type=float, default=(0.0, 0.0), metavar=("T", "Z"))
    q = sub.add_parser("preview", help="render a simulated case from the evidence folder")
    q.add_argument("case", nargs="?", help="run without a case to list the saved examples")
    q.add_argument("--out", type=Path)
    return opts


def new_json(path, x):
    if path.exists():
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(x, f, indent=2, allow_nan=False)
        f.write("\n")


def geometry(a):
    p = PLANS[a.preset]
    if a.tr is not None:
        p = replace(p, tr=a.tr)
    c = Cal()
    if a.cal is not None:
        j = json.loads(a.cal.read_text())
        if j.get("schema") != "mm-cal-1" or j.get("origin") != "hardware":
            raise ValueError(
                "Use the calibration output from measured hardware, never a simulation"
            )
        c = Cal(**j["cal"])
        if a.task != "plan" and (abs(j["hz"] - a.hz) > 2500 or j["width"] != a.width):
            raise ValueError("Different tuning from calibration. Check frequency and pulse length.")
    if a.steps is not None:
        c = replace(c, steps=a.steps)
    if a.direction is not None:
        c = replace(c, direction=a.direction)
    p.pulses(c)
    return p, c


def progress():
    state = [-1]

    def show(n, total, h, pos):
        m = int(100 * n / total)
        if m > state[0]:
            print(
                f"{m:3d}%    frame {n}/{total}    view {h + 1}    relative steps {pos}", flush=True
            )
            state[0] = m

    return show


def summary(stats):
    return {k: v for k, v in stats.items() if k not in ("references", "changes")}


def verified_render(j, origin, meta, arrays, folder):
    meta = dict(meta, linear_noise_mV=standard_error(arrays, j.plan, j.cal))
    im = render(
        arrays["kspace"], j.plan, j.cal, origin, folder, summary=meta, hold=bool(meta["flags"])
    )
    write_run(folder, arrays["kspace"], j.plan, j.cal, origin, meta, im.real.max())


def main(argv=None):
    a = parser().parse_args(argv)
    if a.task == "list":
        print("Preset      Type         nominal min    Field (mm)     Raw GB")
        for n, p in PLANS.items():
            kind = "fixed" if p.angles == 1 else ("end" if p.nz == 1 else "volume")
            f = f"{p.fov:g}" if p.nz == 1 else f"{p.fov:g} × {p.fovz:g}"
            print(f"{n:<11} {kind:<8} {p.seconds / 60:13.1f}    {f:<13} {p.bytes / 1e9:6.2f}")
        print("Includes 5 s rests. Allow extra for motion, USB and checks.")
        return 0
    measured = None
    if a.task == "survey":
        pretty(read_survey(a.csv))
        return 0
    if a.task in ("qualify", "check") and a.survey:
        measured = read_survey(a.survey)
        a.centres = measured["centres_mm"]
    if a.task == "preview":
        presets = set(json.loads((OUT / "trials.json").read_text())["cases"])
        presets.update(
            v["case"] for v in json.loads((OUT / "slices.json").read_text())["cases"].values()
        )
        if not a.case:
            print("\n".join(sorted(presets)))
            return 0
        if not a.out:
            raise ValueError("Set --out to a new directory")
        if a.case not in presets:
            raise ValueError("Unknown preview case")
        with np.load(OUT / (a.case + ".npz"), allow_pickle=False) as d:
            h = json.loads(str(d["metadata"]))
            p, c = Plan(**h["plan"]), Cal(**h["cal"])
            a.out.mkdir(parents=True, exist_ok=False)
            render(d["kspace"], p, c, "simulated", a.out, summary=h)
            print(a.out / "image.png")
        return 0
    if a.task == "calibrate":
        out = from_paths(a.csv)
        new_json(a.out, out)
        pretty(out)
        return 0
    if a.task == "qualify":
        from qualify import review

        v = review(a.scans, a.blank, a.liquid, a.placements, a.axis, a.offset, a.centres, a.dark)
        v["independent_survey"] = measured
        new_json(a.out, v)
        if measured:
            pretty({s: measured[s] for s in ("width_upper_mm", "gap_upper_mm")})
        pretty(
            {
                k: v[k]
                for k in (
                    "origin",
                    "positive_and_control_screen",
                    "hold_reasons",
                    "physical_release",
                    "limitations",
                )
            }
        )
        return 2 if v["hold_reasons"] else 0
    if a.task == "pilot-check":
        x = probe_check(a.blank, a.wet)
        pretty(x)
        return 2 if x["hold_reasons"] else 0
    if a.task in ("verify", "check", "pattern", "depth-check"):
        j, origin, meta, arrays = replay(a.folder, progress())
        print(f"{origin.upper()}   capture replay matched")
        if a.task == "depth-check":
            if j.pilot:
                raise ValueError("Need a 3D scan")
            x = step_check(arrays, j.plan, j.cal)
            x.update(origin=origin, quality_flags=meta["flags"])
            new_json(a.out, x)
            pretty(x)
            return 2 if meta["flags"] or x["profiles"]["full"]["order"] == "inconclusive" else 0
        if a.task == "pattern":
            if j.pilot:
                raise ValueError("Need an image run")
            from pattern import classify_array, format_grid

            x = classify_array(arrays, j.plan, j.cal, a.pitch, a.offset, a.twist)
            x.update(origin=origin, quality_flags=meta["flags"])
            new_json(a.out, x)
            print(x["description"])
            print(format_grid(x["grid"]))
            return 2 if x["unresolved"] or meta["flags"] else 0
        if a.task == "check":
            if j.pilot:
                raise ValueError("Need an image run")
            x = triplet_check(arrays, j.plan, j.cal, a.axis, a.offset, a.centres, dark=a.dark)
            x["independent_survey"] = measured
            if measured:
                pretty({s: measured[s] for s in ("width_upper_mm", "gap_upper_mm")})
            x.update(origin=origin, quality_flags=meta["flags"])
            new_json(a.out, x)
            pretty(
                {k: {n: z for n, z in v.items() if n != "trace_mV"} for k, v in x["scores"].items()}
            )
            return 0 if x["pass_all"] and not meta["flags"] else 2
        if a.out:
            if j.pilot:
                raise ValueError("No image in pilot")
            a.out.mkdir(parents=True, exist_ok=False)
            verified_render(j, origin, meta, arrays, a.out)
        pretty(meta if j.pilot else summary(meta))
        return 2 if meta["flags"] else 0
    p, c = geometry(a)
    if a.task == "plan":
        pretty(overview(p, c))
        if a.cal is None:
            print("Nominal field. No spatial calibration supplied.")
        return 0
    if a.task == "probe":
        p = replace(p, echoes=a.echoes)
        if a.pairs < 4:
            raise ValueError("The pilot needs at least four pairs")
        j = Job(p, c, a.hz, a.width, pilot=a.pairs)
    else:
        takeup = (256 if p.angles > 1 else 0) if a.takeup is None else a.takeup
        j = Job(p, c, a.hz, a.width, takeup, a.period)
        if a.cal is None:
            print("Nominal spatial scale. Use a separate measured calibration for feature testing.")
    j.validate()
    print(f"{j.frames} frames, {j.size} raw bytes. Supervise powered operation. Interrupt to stop.")
    stats, arrays = capture(j, a.out, a.port, covered=a.covered, progress=progress())
    if not j.pilot:
        print("Outputs off. Checking raw records before export.")
        rj, origin, stats, arrays = replay(a.out, progress())
        verified_render(rj, origin, stats, arrays, a.out)
    pretty(stats if j.pilot else summary(stats))
    return 2 if stats["flags"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, InstrumentError, KeyboardInterrupt) as ex:
        print("Stopped.", str(ex) or type(ex).__name__, file=sys.stderr)
        sys.exit(1)
