"""Offline contract, fault and phase tests. No USB access."""

import unittest as ut
from unittest.mock import patch
import tempfile
import zlib
import json
from pathlib import Path
import numpy as np
from virtual import (
    Wire,
    Synth,
    Train,
    Job,
    Console,
    InstrumentError,
    capture,
    replay,
    session,
    replace,
    PLANS,
    Plan,
    linear,
    Cal,
)
from instrument import Device, Shot, Frame
from train import V_PER_COUNT_MV, decode
from encoding import axis, polarities, SPAN
from combine import assemble, order_indices
from profiles import evaluate, width
from analysis_mm import probe_check, standard_error
from calibrate import fit, centre
from load_check import screen
from mm import main
from native import Shot as CShot, compile_plan, crc
from contextlib import redirect_stdout
import io


def spec(**kw):
    o = dict(hz=1536509, width=41, tau=3700, t=-10, a=52, phase=2, echoes=24)
    return Train(**{**o, **kw})


def tiny():
    return Job(Plan(2, 3, 3, 10.4, 10.4, 3400, 4, 12, echoes=4), Cal(), 1539559, 41, 20)


class Planner(ut.TestCase):
    def test_duration_bounds(self):
        for name, p in PLANS.items():
            n = 0
            positions = []
            for h, j, i, t, a, pos, m, role in p.order(Cal()):
                n += m * 2
                if role == "begin":
                    positions.append(pos)
                s = spec(t=t, a=a, tau=p.tau)
                self.assertTrue(s.command().startswith("TRAIN "))
                if h == 0:
                    u = compile_plan(
                        CShot(4, s.hz, s.width, s.tau, s.t, s.a, s.phase, 140, 140, 24)
                    )
                    self.assertEqual(
                        (u.first_sample, u.count, u.centre_us, u.dds_step),
                        (s.first, s.n, s.centre, s.step),
                    )
            self.assertEqual(len(set(positions)), p.angles)
            self.assertEqual(n, p.shots)
            self.assertEqual(n * 147840, p.bytes)
            self.assertEqual(len(set(order_indices(p, Cal()))), p.nz * p.nr)

    def test_ranges(self):
        for key, value in [
            ("hz", 1000000),
            ("width", 61),
            ("a", 3281),
            ("t", -3281),
            ("phase", 1),
            ("tau", 4001),
            ("echoes", 25),
            ("echoes", 8.0),
        ]:
            with self.assertRaises(ValueError):
                spec(**{key: value}).command()
        for change in (
            dict(direction=0),
            dict(gt=5),
            dict(off_a=8),
            dict(off_a=float("nan")),
            dict(steps=-1),
            dict(gt=-4.1),
        ):
            with self.assertRaises(ValueError):
                PLANS["volume"].pulses(Cal(**change))
        for kw in (
            dict(tr=0.24),
            dict(nz=2),
            dict(nr=3.0),
            dict(angles=0),
            dict(fov=float("inf")),
            dict(ref=1),
        ):
            with self.assertRaises(ValueError):
                replace(PLANS["volume"], **kw).pulses(Cal())

    def test_demodulator(self):
        r = np.random.default_rng(42)
        for hz in (1100000, 1536509, 1567577, 2000000):
            s = spec(hz=hz)
            v = r.integers(10, 246, size=s.n, dtype="u1")
            self.assertEqual(crc(v.tobytes()), zlib.crc32(v))
            m = decode(s, 1, 1, 50, zlib.crc32(v), v, None)
            other = [
                Frame(Shot(), 1, s.first + 22 * 1400 * i, s.centre + 1400 * i, s.step, 1, y)
                for i, y in enumerate(m.samples)
            ]
            for span, off in [(104, -60), (104, 60), (SPAN, 0)]:
                expected = [f.demod(span, off).conjugate() * V_PER_COUNT_MV for f in other]
                np.testing.assert_allclose(m.measure(span, off), expected, rtol=0, atol=2e-8)

    def test_echo_phasing(self):
        for n in (1, 4, 8, 16, 24):
            p = replace(tiny().plan, echoes=n)
            r = np.random.default_rng(n)
            target = r.normal(size=(2, 10)) + 1j * r.normal(size=(2, 10))
            target[:, [0, -1]] = 10
            a = np.repeat(target[:, :, None], n, axis=2)
            a[:, :, 1::2] = a[:, :, 1::2].conj()
            a *= np.exp(1j * np.array([0.86, -2.8])[:, None, None]) * polarities(n)
            y = assemble(a, p, Cal())
            np.testing.assert_allclose(
                y.reshape(2, -1)[:, order_indices(p, Cal())], target[:, :-1], atol=1e-12
            )

    def test_spatial_operator(self):
        for q in ("detail", "end", "volume", "wide"):
            p = PLANS[q]
            c = Cal(off_t=0.22, off_a=0.95)
            r = np.random.default_rng(55)
            k = r.normal(size=p.shape) + 1j * r.normal(size=p.shape)
            v = linear(k, p, c, 15, 17)
            g = [axis(t, l) for t, l in zip(v.shape, (p.fovz, p.fov, p.fov))]
            idx = np.array([r.integers(0, t, size=9) for t in v.shape])
            xyz = np.stack([m[ix] for m, ix in zip(g, idx)][::-1], axis=1)
            np.testing.assert_allclose(evaluate(xyz, p, c) @ k.ravel(), v[tuple(idx)], atol=1e-12)
            self.assertTrue(0.85 < width(p, c, [1.0, 0.0, 0.0]) < 1.01)

    def test_calibration(self):
        pos = np.array([[0, 0], [-2, 0], [2, 0], [0, -2], [0, 2], [1.5, -1.5]], dtype=float)
        gains = np.array([0.97, 1.08])
        offset = np.array([0.23, 1.19])
        apparent = (pos + offset) * gains
        sol, err = fit(pos, apparent)
        np.testing.assert_allclose([sol.off_t, sol.off_a], offset)
        self.assertAlmostEqual(sol.ga, Cal().ga * gains[1])
        apparent[-1, 0] += 0.32
        with self.assertRaises(ValueError):
            fit(pos, apparent)
        with self.assertRaises(ValueError):
            fit(pos[:5], apparent[:5])
        with self.assertRaises(ValueError):
            centre(np.zeros(PLANS["cal"].shape), PLANS["cal"], Cal())

    def test_check_values(self):
        b = dict(
            V5_upper=5.1,
            driver_V5_lower=4.8,
            T_path_ohm_lower=8.0,
            A_path_ohm_lower=7.1,
            T_A_upper=0.61,
            A_A_upper=0.71,
            RF_A_rms_during_upper=0.41,
            tank_V_rms_during_upper=25.0,
            tank_abs_V_peak_upper=37.0,
            DC_A_upper=1.5,
            board_max_C=46.0,
        )
        self.assertFalse(screen(b)["flags"])
        self.assertFalse(screen(b)["release"])
        self.assertEqual(len(screen({**b, "T_A_upper": 0.77, "A_A_upper": 0.83})["flags"]), 2)
        with self.assertRaises(ValueError):
            screen({**b, "T_A_upper": float("nan")})


class Link(ut.TestCase):
    def test_legacy(self):
        for mode in range(4):
            w = Wire(None)
            s = Shot(mode, 1536509, 41, 2000, 0, 0, 2, 100, 170)
            old = w.exchange
            w.exchange = lambda cmd, raw: old(
                cmd, b"\x75" * (270 * 22) if cmd.startswith(b"SHOT") else raw
            )
            with w.timing(), Device("LAB", covered=True, link=w) as u:
                f = u.shot(s)
                np.testing.assert_array_equal(f.samples, 117)
            self.assertFalse(w.so.virtual_armed())

    def test_parser(self):
        w = Wire(None)
        x = spec().command().encode()
        self.assertEqual(w.exchange(x), b"ERR ARM\n")
        self.assertEqual(w.exchange(b"ARM COVERED"), b"OK ARMED\n")
        w.sleep(61)
        self.assertEqual(w.exchange(x), b"ERR ARM\n")
        for q in (
            x + b" 1",
            x[:-1],
            x.replace(b"-10", b"-5000"),
            x.replace(b"1536509", b"99999999999999999999"),
            b"MOVE 0 2700",
            b"MOVE -1 2700",
            b"MOVE 8 1000",
            b"SHOT 4 1536509 41 3700 0 0 2 140 140",
        ):
            w.exchange(b"ARM COVERED")
            self.assertTrue(w.exchange(q).startswith(b"ERR"))
            self.assertFalse(w.so.virtual_armed())
        self.assertEqual(w.so.get_steps(), 0)

    def test_refusal(self):
        w = Wire(Synth())
        with w.timing(), Console("LAB", link=w) as u:
            with self.assertRaises(InstrumentError):
                u.train(spec())
        self.assertEqual(w.so.get_frames(), 0)
        self.assertNotIn(b"ARM COVERED", w.log)
        w = Wire(Synth())
        w.external = False
        with w.timing(), Console("LAB", link=w, covered=True) as u:
            with self.assertRaises(InstrumentError):
                u.train(spec())
        self.assertEqual(w.so.get_frames(), 0)

    def test_incompatible(self):
        w = Wire(None)
        w.fault = lambda cmd, b: b"ERR COMMAND\n" if cmd == b"CAPS" else b
        with self.assertRaises(InstrumentError):
            Console("LAB", link=w, covered=True)
        self.assertTrue(w.closed)
        self.assertNotIn(b"ARM COVERED", w.log)

    def test_interrupts(self):
        for key in (
            "clock",
            "echo",
            "crc",
            "last",
            "sequence",
            "clipping",
            "peak",
            "disconnect",
            "short",
            "grad",
        ):
            w = Wire(Synth())

            def fault(cmd, b):
                if not cmd.startswith(b"TRAIN"):
                    return b
                if key == "short":
                    return b[:-104]
                if key == "last":
                    return b[:-1] + b"!"
                if key == "crc":
                    return b[:-2] + bytes([b[-2] ^ 1]) + b[-1:]
                if key == "clipping":
                    header, data = b.split(b"\n", 1)
                    data = bytes(16) + data[16:]
                    return header[:-8] + f"{zlib.crc32(data[:-1]):08x}".encode() + b"\n" + data
                index = {"sequence": 1, "echo": 12, "clock": 5, "grad": 9}.get(key)
                if index:
                    header, data = b.split(b"\n", 1)
                    q = header.split()
                    q[index] = b"9999"
                    return b" ".join(q) + b"\n" + data
                return b

            with w.timing(), Console("LAB", link=w, covered=True) as u:
                u.train(spec())
                w.fault = fault
                if key == "peak":
                    w.peak = 3850
                if key == "disconnect":
                    w.external = False
                with self.assertRaises(InstrumentError, msg=key):
                    u.train(spec())
            self.assertFalse(w.so.virtual_armed(), key)

    def test_capture_and_damage(self):
        w = Wire(Synth())
        with w.timing(), tempfile.TemporaryDirectory() as d:
            root = Path(d) / "data"
            j = tiny()
            stats, a = capture(j, root, "TEST", covered=True, link=w)
            self.assertEqual((root / "wire.bin").stat().st_size, j.size)
            self.assertTrue(w.closed)
            self.assertFalse(w.so.virtual_armed())
            self.assertEqual(w.so.get_steps(), j.takeup + int(j.plan.pulses(j.cal)[2][-1]))
            self.assertEqual(stats["frames"], j.frames)
            self.assertEqual(replay(root)[1], "emulated")
            self.assertGreater(standard_error(a, j.plan, j.cal), 0.0)
            self.assertAlmostEqual(stats["mean_interval_s"], j.plan.tr)
            with self.assertRaises(FileExistsError):
                capture(j, root, "TEST", covered=True, link=w)
            f = root / "wire.bin"
            v = bytearray(f.read_bytes())
            for i in [8, 20, 24, 76, 108]:
                v[i] ^= 7
                f.write_bytes(v)
                with self.assertRaises(InstrumentError):
                    replay(root)
                # Recompute the file hash deliberately to exercise frame-level checks too.
                q = json.loads((root / "run.json").read_text())
                q["hashes"]["wire.bin"] = session.digest(f)
                session.save_json(root / "run.json", q)
                with self.assertRaises(InstrumentError):
                    replay(root)
                v[i] ^= 7

    def test_abort(self):
        w = Wire(Synth())
        w.peak = 3980
        with w.timing(), tempfile.TemporaryDirectory() as d:
            root = Path(d) / "data"
            with self.assertRaises(InstrumentError):
                capture(tiny(), root, "TEST", covered=True, link=w)
            self.assertEqual(json.loads((root / "run.json").read_text())["state"], "stopped")
            with self.assertRaises(InstrumentError):
                replay(root)
            self.assertFalse((root / "measurements.npz").exists())
            self.assertFalse(w.so.virtual_armed())

    def test_pilots(self):
        j = replace(tiny(), takeup=0, pilot=24)
        with tempfile.TemporaryDirectory() as d:
            dry = Path(d) / "blank"
            wet = Path(d) / "oil"
            for folder in (dry, wet):
                b = Synth()
                if folder == dry:
                    b.iq = lambda s, *_: np.zeros(s.echoes)
                w = Wire(b)
                with w.timing():
                    capture(j, folder, "TEST", covered=True, link=w)
                self.assertEqual(w.so.get_steps(), 0)
            q = probe_check(dry, wet)
            self.assertTrue(q["comparison"]["ratio"] > 5)
            self.assertTrue(any("short train" in z for z in q["hold_reasons"]))
            with self.assertRaises(ValueError):
                probe_check(wet, wet)

    def test_offline(self):
        with (
            patch("instrument.serial.Serial", side_effect=AssertionError("unexpected port")),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(main(["list"]), 0)
            self.assertEqual(main(["plan", "volume"]), 0)
            self.assertEqual(main(["preview"]), 0)


if __name__ == "__main__":
    ut.main()
