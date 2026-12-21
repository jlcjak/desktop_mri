"""Replay the archived six-axis mechanical *model* on the mm-2 step lists.
Releases the windings for 5 s between stops. Does not simulate hours of creep.
Only the scheduling loop and a diagnostic print change in a temporary build. Command ratios vary per simulated gearbox measured in v1.
"""

import numpy as np
from pathlib import Path
import tempfile
import subprocess
import csv
import sys
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace

D = Path(__file__).parent.resolve()
ENG = D.parents[1] / "engineering"
sys.path[:0] = [str(ENG), str(D.parent / "host")]
from motion import Case
import retention
from encoding import PLANS, Cal


def binary(tmp):
    source = (ENG / "indexer.cpp").read_text()
    for before, after in [
        (
            "int next=round(64*p.cmdgear*i/p.segments);",
            "int next=nearbyint(64*p.cmdgear*i/p.segments);",
        ),
        ("integrate(260000,0);", "integrate(5000000,0);"),
        ("i<=p.segments;i++", "i<p.segments/2;i++"),
        ("int wait=round(p.length*1.e6*i/p.segments)-us;", "int wait=5000000;"),
        (
            "locked.checkStop(j[3].pos,raw);",
            """locked.checkStop(j[3].pos,raw);
             fprintf(stderr,"%d,%.9g,%.9g,%.9g\\n",next,x,raw,
                       raw+(locked.caddy.q-j[3].pos-locked.caddy.datum)*deg);""",
        ),
    ]:
        assert source.count(before) == 1
        source = source.replace(before, after)
    file = Path(tmp) / "tour.cpp"
    file.write_text(source)
    exe = file.with_suffix("")
    subprocess.run(
        ["c++", "-std=c++17", "-DPOSTFIT", "-O3", "-I", str(ENG), str(file), "-o", str(exe)],
        check=True,
    )
    return exe


def one(exe, c, n, loose=False):
    mode, clear, K, dry, damp = (
        ("loose", 0.10, 30, 0.02, 0.2) if loose else ("snug", 0.10, 30, 1.5, 0.2)
    )
    c = replace(c, period_us=2700, stops=2 * n, take_up=256)
    r = subprocess.run(
        [exe, *map(str, asdict(c).values()), "-", *map(str, [clear, K, dry, damp, 0.09])],
        capture_output=True,
        text=True,
        check=True,
    )
    a, b = r.stdout.splitlines()

    def read(keys, s):
        u = list(map(float, s.split(",")))
        assert len(u) == len(keys) and np.isfinite(u).all()
        return dict(zip(keys, u))

    t = read(retention.fields, a)
    del t["load_J_micro"]
    result = dict(
        mode=mode,
        hole_over_pin_mm=clear,
        pin_stiff_N_mm=K,
        grip_mNm=dry,
        damping_ratio=damp,
        **asdict(c),
        **t,
        **read(retention.rkeys, b),
    )
    rows = np.fromstring(r.stderr.replace("\n", ",").strip(","), sep=",").reshape((-1, 4))
    expected = np.rint(np.arange(1, n) * c.command * 64 / (2 * n))
    assert np.array_equal(rows[:, 0], expected), [rows[:, 0], expected]
    return result, rows


def run():
    with (ENG / "results/motion-sensitivity.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["trial"] == "balanced_lined"]
    cases = [Case(**{k: type(v)(float(r[k])) for k, v in asdict(Case()).items()}) for r in rows]
    assert len(cases) == 160
    out = dict(
        note=__doc__,
        conditions="Assumed balanced, lined parameter family. Positive post-print key plus shims. Angle zero defined after 256 forward steps. No missed-step sensing, material testing or validation of a print. The inherited length_s and stops fields are the v1 scheduler inputs. Only the half-turn positions listed under poses are used.",
        pose_fields=[
            "half_steps_from_origin",
            "barrel_deg",
            "barrel_error_deg",
            "insert_error_deg",
        ],
        quantiles=["min", "median", "p95", "max"],
        modes={},
    )
    with tempfile.TemporaryDirectory() as td, ThreadPoolExecutor(max_workers=10) as ex:
        exe = binary(td)
        for key in ("volume", "end", "wide"):
            plan = PLANS[key]
            n = plan.angles
            base, poses = one(exe, Case(), n)
            twice, refined = one(exe, replace(Case(), dt_us=10), n)
            assert np.array_equal(np.r_[0, poses[:, 0]], plan.pulses(Cal())[2])
            row = dict(
                nominal=base,
                views=n,
                poses=poses.tolist(),
                refined_half_dt=twice,
                difference_deg=float(np.max(abs(refined[:, 3] - poses[:, 3]))),
            )
            for loose in (False, True):
                group = list(ex.map(lambda case: one(exe, case, n, loose)[0], cases))
                stats = retention.report(group)
                stats["max_after_5s_rad_s"] = max(q["last_residual_rad_s"] for q in group)
                stats["in_plane_arc_at_r4_mm"] = 4.0 * np.deg2rad(
                    stats["summary"]["worst_insert_stop_deg"][-1]
                )
                row["loose" if loose else "snug"] = stats
                print(
                    key,
                    loose,
                    stats["summary"]["worst_insert_stop_deg"],
                    stats["stop_over_1p5_deg"],
                    flush=True,
                )
            out["modes"][key] = row
    (D.parent / "output/indexing.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    run()
