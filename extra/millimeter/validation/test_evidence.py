"""Bench-analysis regression against saved simulations. Never connects to USB."""

from contextlib import redirect_stdout
from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from virtual import Job, PLANS, Cal
from analysis_mm import triplet_check, step_check, standard_error
from combine import assemble
from export_view import write_run
from mm import main
from pattern import classify_array, classify, sites
from profiles import dark_score
from survey import read
from qualify import compare_runs
from calibrate import from_paths

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"


def evidence(key):
    meta = json.loads((OUT / (key + ".json")).read_text())
    j = Job.load(meta["job"])
    with np.load(OUT / (key + ".npz"), allow_pickle=False) as f:
        assert str(f["origin"]) == "emulated"
        a = {k: f[k] for k in ("kspace", "odd", "even", "pair_mean_variance")}
    return j, meta, a


class CheckEvidence(unittest.TestCase):
    def test_scored_frames(self):
        for k, pos, axis in [
            ("raw-three", True, "Z"),
            ("raw-missing", False, "Z"),
            ("wire-detail", True, "Z"),
            ("wire-volume", False, "X"),
            ("wire-deep", True, "X"),
            ("wire-slices", True, "X"),
        ]:
            with self.subTest(key=k):
                j, m, a = evidence(k)
                score = triplet_check(a, j.plan, j.cal, axis)
                self.assertEqual(score["pass_all"], pos)
                for split, item in score["scores"].items():
                    saved = m["split"]["scores"][split]
                    self.assertEqual(item["pass_line"], saved["pass_line"])
                    np.testing.assert_allclose(item["trace_mV"], saved["trace_mV"], atol=2e-10)

    def test_malformed(self):
        j, m, a = evidence("raw-three")
        for v in [np.zeros((1, 1)), a["pair_mean_variance"] * np.nan, a["pair_mean_variance"] * -1]:
            with self.assertRaises(ValueError):
                standard_error({"pair_mean_variance": v}, j.plan, j.cal)
        for axis, offset, centres in [
            ("X", (0, 0, 0), (-2, 0, 2)),
            ("Z", (0, 0, 1), (-2, 0, 2)),
            ("Z", (0, 1, 0), (-2, 0, 2)),
            ("Z", (0, 0, 0), (2, 0, -2)),
            ("T", (0, 0, 0), (-2, np.nan, 2)),
        ]:
            with self.assertRaises(ValueError):
                triplet_check(a, j.plan, j.cal, axis, offset, centres)
        with self.assertRaises(ValueError):
            step_check(a, j.plan, j.cal)
        with self.assertRaises(ValueError):
            assemble(a["odd"][..., 1:], j.plan, j.cal)

    def test_blind(self):
        j, m, a = evidence("raw-pattern")
        r = classify_array(a, j.plan, j.cal, 2.02, (0.15, -0.17), 2.6)
        self.assertEqual(r["grid"], m["truth"])
        self.assertEqual(r["unresolved"], 0)
        self.assertGreater(classify_array(a, j.plan, j.cal)["unresolved"], 0)
        for value in (np.zeros(16), np.r_[20.0, 30.0, np.zeros(14)]):
            self.assertTrue(np.all(classify(value, 1.0)[0] == -1))
        for bad in (np.zeros(15), np.full(16, np.nan)):
            with self.assertRaises(ValueError):
                classify(bad, 1.0)
        for pitch, pos, angle in [
            (1.8, (0, 0), 0),
            (2.0, (0.7, 0), 0),
            (2.0, (0, np.nan), 0),
            (2.0, (0, 0), 9),
        ]:
            with self.assertRaises(ValueError):
                sites(pitch, pos, angle)

    def test_rods(self):
        self.assertTrue(dark_score(np.array([1.0, 10.0, 2.0, 11.0, 3.0]), 1.0))
        for v in [[1.0, 10.0, 10.0, 11.0, 3.0], [1, 1, 1, 1, 1], [9, 10, 1, 10, 1]]:
            self.assertFalse(dark_score(v, 1.0))
        for v, s in [([1] * 3, 1.0), ([1] * 5, 0.0), ([1, 1, np.nan, 1, 1], 1.0)]:
            with self.assertRaises(ValueError):
                dark_score(v, s)

    def test_controls(self):
        j, _, a = evidence("raw-three")
        _, _, b = evidence("raw-missing")

        def item(name):
            return (
                j,
                "emulated",
                dict(flags=["bad"] if name == "bad" else []),
                b if name.startswith("control") else a,
            )

        with (
            patch("qualify.replay", side_effect=item),
            patch("qualify.digest", side_effect=lambda n: n.parent.name),
        ):
            for wrong in [("a", "a", "control1", "control2"), ("a", "b", "control")]:
                with self.assertRaises(ValueError):
                    compare_runs(wrong, "Z", (0.0, 0.0, 0.0), (-2, 0, 2))
            _, _, _, warnings = compare_runs(
                ["a", "b", "control1", "control2"], "Z", (0.0, 0.0, 0.0), (-2, 0, 2)
            )
            self.assertFalse(warnings)
            _, _, _, warnings = compare_runs(
                ["control1", "bad", "c", "control2"], "Z", (0.0, 0.0, 0.0), (-2, 0, 2)
            )
            self.assertEqual(len(warnings), 3)

    def test_registration(self):
        j, _, a = evidence("raw-three")
        cal = replace(j, plan=PLANS["cal"], cal=Cal())
        fake = (cal, "emulated", dict(flags=[]), {"kspace": np.ones(cal.plan.shape)})
        with tempfile.TemporaryDirectory() as top:
            file = Path(top) / "register.csv"
            with (
                patch("session.replay", return_value=fake),
                patch("session.digest", return_value="repeat"),
                patch("calibrate.centre", return_value=(np.zeros(2), 1)),
            ):
                for tail in ("a,0,0\na,0,0", "a,0,0\nb,1,2", "c,,0"):
                    file.write_text("run,y_mm,z_mm\n" + tail + "\n")
                    with self.assertRaises(ValueError):
                        from_paths(file)

    def test_dimensions(self):
        with self.assertRaises(ValueError):
            read(ROOT / "host/edge-survey.csv")
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "survey.csv"

            def make(width, pitch, e):
                data = "feature,left_mm,right_mm,edge_error_mm\n"
                data += "".join(
                    f"{i + 2},{pitch * i - width / 2},{pitch * i + width / 2},{e}\n"
                    for i in [-1, 0, 1]
                )
                file.write_text(data)
                return read(file)

            v = make(0.98, 1.96, 0.008)
            self.assertTrue(v["widths_at_most_1mm"] and v["gaps_at_most_1mm"])
            v = make(1.0, 2.0, 0.01)
            self.assertFalse(v["widths_at_most_1mm"] or v["gaps_at_most_1mm"])
            self.assertAlmostEqual(v["gap_upper_mm"], 1.02)
            for args in [(1.0, 0.98, 0.01), (1.0, 2.0, 0.0), (1.0, 2.0, float("nan"))]:
                with self.assertRaises(ValueError):
                    make(*args)

    def test_moving_adc(self):
        for kind, expect in [
            ("forward", "middle toward cap"),
            ("reversed", "outer pair toward cap"),
            ("flat", "inconclusive"),
        ]:
            j, meta, a = evidence("depth-wire-" + kind)
            level = step_check(a, j.plan, j.cal)
            self.assertEqual(level["profiles"]["full"]["order"], expect)
            self.assertEqual(level["agreement"], "inconclusive")
            self.assertEqual(meta["depth"]["profiles"]["full"]["order"], expect)
            self.assertTrue(triplet_check(a, j.plan, j.cal, "X")["pass_all"])
            self.assertEqual(j.frames, 90720)
            self.assertEqual(meta["quality"]["flags"], [])

    def test_step(self):
        for case, order in [
            ("step", "middle toward cap"),
            ("step-reversed", "outer pair toward cap"),
            ("x", "inconclusive"),
        ]:
            with np.load(OUT / ("slices-" + case + ".npz"), allow_pickle=False) as d:
                m = json.loads(str(d["metadata"]))
                c = Cal(**m["cal"])
                p = PLANS["slices"]
                mean = d["signals_mV"]
                # Exact mean for checking sign only, with the analytical noise for weighting.
                from combine import echo_weights

                counts = np.full(mean.shape[:2], p.pairs)
                counts[:, [0, -1]] = p.ref
                v = np.sum(echo_weights(p) ** 2) * m["sigma_single_echo_mV"] ** 2 / (2 * counts)
                arrays = dict(
                    kspace=assemble(mean, p, c), odd=mean, even=mean, pair_mean_variance=v
                )
                self.assertEqual(step_check(arrays, p, c)["profiles"]["full"]["order"], order)

    def test_emulated_origin(self):
        j, m, a = evidence("raw-three")
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            target = Path(tmp) / "score.json"
            html = Path(tmp) / "view.html"
            meta = dict(linear_noise_mV=0.0029, projected_full_scan_minutes=75.0, flags=["weak"])
            write_run(html.parent, a["kspace"], j.plan, j.cal, "emulated", meta, 1.0)
            self.assertIn("Emulation only · QUALITY HOLD", html.read_text())
            self.assertNotIn("___ACQUISITIONS___", html.read_text())
            with self.assertRaises(ValueError):
                write_run(html.parent, a["kspace"], j.plan, j.cal, "unknown", meta, 1.0)
            with patch("mm.replay", return_value=(j, "emulated", meta, a)):
                code = main(["check", tmp, "--axis", "Z", "--out", str(target)])
                self.assertEqual(code, 2)
                self.assertEqual(json.loads(target.read_text())["origin"], "emulated")
                with self.assertRaises(FileExistsError):
                    main(["check", tmp, "--axis", "Z", "--out", str(target)])
            with self.assertRaises(ValueError):
                main(["plan", "detail", "--cal", str(OUT / "synthetic-calibration.json")])


if __name__ == "__main__":
    unittest.main()
