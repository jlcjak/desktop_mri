"""Virtual mm-2 console. The unmodified parser, command and C planner are executed.
No serial port, flash, PIO or analog electronics are used here.
"""

from pathlib import Path
import numpy as np
from unittest.mock import patch
from contextlib import contextmanager
import io
import ctypes as ct
import functools
import sys
import tempfile
import subprocess

D = Path(__file__).parent.resolve()
F = D.parent / "firmware"
sys.path[:0] = [str(F), str(D.parent / "host"), str(D.parents[1] / "engineering")]
from train import Train, Console as Console, InstrumentError as InstrumentError, V_PER_COUNT_MV
from encoding import Plan as Plan, PLANS, Cal, axis as axis, linear as linear
import session as session
from session import Job, capture, replay
from scipy.spatial.transform import Rotation
from dataclasses import replace as replace


@functools.lru_cache(maxsize=1)
def build():
    code = (F / "main.c").read_text()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "usb.so"
        (path.parent / "dispatch.inc").write_text(
            code[code.index("static void report_error") : code.index("int main(void)")]
        )
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-O3",
                "-Wall",
                "-Werror",
                "-shared",
                "-fPIC",
                "-I",
                str(path.parent),
                "-I",
                str(F),
                str(D / "usb_stub.c"),
                str(F / "sequence.c"),
                "-o",
                str(path),
            ],
            check=True,
        )
        so = ct.CDLL(str(path))
    so.transact.argtypes = [
        ct.c_char_p,
        ct.c_char_p,
        ct.c_int,
        ct.c_int,
        ct.c_int,
        ct.c_uint64,
        ct.c_void_p,
    ]
    so.transact.restype = ct.c_int
    so.virtual_time.restype = ct.c_uint64
    so.get_steps.restype = ct.c_uint32
    return so


class Wire:
    def __init__(self, body, start=4294700000):
        self.so = build()
        self.so.boot_virtual()
        self.io = io.BytesIO()
        self.out = ct.create_string_buffer(160000)
        self.body = body
        self.t = start
        self.closed = False
        self.external = 1
        self.peak = 1640
        self.fault = None
        self.log = []
        self.received = 0
        self.noisy_range = []

    def exchange(self, cmd, raw=b""):
        assert not self.closed
        n = self.so.transact(cmd, raw, len(raw), self.peak, self.external, int(self.t), self.out)
        self.t = self.so.virtual_time()
        return self.out[:n]

    def monotonic(self):
        return self.t * 1e-6

    def sleep(self, s):
        self.t += round(s * 1e6)

    def write(self, buf):
        cmd = buf.strip()
        body = b""
        if self.body is not None and cmd.startswith(b"TRAIN "):
            s = Train(*map(int, cmd.split()[1:]))
            body = self.body(s, int(self.so.get_steps()), self.so.get_frames())
            self.received += len(body)
        packet = self.exchange(cmd, body)
        if not body:
            self.log.append(cmd)
        if self.fault:
            packet = self.fault(cmd, packet)
        self.io = io.BytesIO(packet)
        return len(buf)

    def readline(self):
        return self.io.readline()

    def read(self, n):
        return self.io.read(n)

    def reset_input_buffer(self):
        self.io = io.BytesIO()

    def close(self):
        self.closed = True

    @contextmanager
    def timing(self):
        with (
            patch("session.time.monotonic", self.monotonic),
            patch("session.time.sleep", self.sleep),
        ):
            yield self


@functools.lru_cache(maxsize=24)
def carriers(step, centre, echoes):
    t = (np.arange(6160) - 2.5) / 22.0 + 0.0015 - 140
    t = t[None, :] + centre + np.arange(echoes)[:, None] * 1400
    ph = (2j * np.pi * 132e6 * step * 1.0e-6 / 2**32) * t
    v = np.exp(ph)
    return np.array(v.real, dtype="f"), np.array(v.imag, dtype="f")


class Synth:
    def __init__(self, seed=8234, noise=2.2):
        self.rng = np.random.default_rng(seed)
        self.noise = noise

    def iq(self, s, pos, frame):
        return (
            np.full(s.echoes, 2.0 + 4j)
            * np.array([1, 1, -1, -1, 1, -1, -1, 1] * 3)[: s.echoes]
            * (1 - s.phase)
        )

    def __call__(self, s, pos, frame):
        # Independent voltage model. Re(A exp(-i wt)) = Re(A) cos + Im(A) sin.
        a = np.asarray(self.iq(s, pos, frame), dtype="F")[:, None]
        c, u = carriers(round(s.hz * 2**32 / 132e6), 256 + 2 * s.tau, s.echoes)
        x = self.rng.standard_normal(c.shape, dtype="f")
        x *= self.noise
        x += 125.1
        x += c * a.real
        x += u * a.imag
        return np.rint(x).clip(0, 255).astype("u1").tobytes()


class Spin(Synth):
    """From ideal laboratory rotations and archived plotted conductors to bytes.
    A physical point and a fixed receiver phase. No inverse-coordinate function.
    """

    def __init__(self, xyz, job, **kw):
        super().__init__(**kw)
        from axis_check import make_plates

        self.arms = make_plates()
        self.xyz = xyz
        self.job = job

    @functools.lru_cache(maxsize=256)
    def field(self, steps):
        from axis_check import induction

        angle = self.job.cal.direction * 2 * np.pi * (steps - self.job.takeup) / self.job.cal.steps
        xyz = Rotation.from_rotvec([0.0, 0.0, angle]).apply(self.xyz)
        return np.array(
            [
                I * induction(arm, [xyz], 24)[0]
                for I, arm in zip((0.6067782765, 0.6902845164), self.arms)
            ]
        )

    @functools.lru_cache(maxsize=1024)
    def signal(self, s, pos):
        def around(cycles):
            return Rotation.from_rotvec([-2 * np.pi * cycles, 0.0, 0.0])

        hz = round(s.hz * 2**32 / 132e6) * 132e6 / 2**32

        def flip(time, q, size):
            return Rotation.from_rotvec(
                around(time * hz * 1e-6 + q * 0.25).apply([0.0, 0.0, -size])
            )

        area = self.field(pos) * 42577478.0 * 1e-6
        before = area @ np.maximum([0, 0], [-s.t, -s.a])
        after = area @ np.maximum([0, 0], [s.t, s.a])
        m = flip(256, s.phase, np.pi / 2).apply([1.0, 0.0, 0.0])
        m = around(s.tau * hz * 1e-6 + before).apply(m)
        m = flip(256 + s.tau, 1, np.pi).apply(m)
        m = around(s.tau * hz * 1e-6 + after).apply(m)
        result = []
        for i in range(s.echoes):
            t = 256 + 2 * s.tau + 1400 * i
            if i:
                m = around(700 * hz * 1e-6).apply(m)
                m = flip(t - 700, int("11010010"[i % 8]), np.pi).apply(m)
                m = around(700 * hz * 1e-6).apply(m)
            # -dMz/dt proportional to My. Random fixed receiver phase.
            a = around(-hz * t * 1e-6 - 0.074).apply(m)
            result.append(3.2 * (a[1] + 1j * a[2]) * np.exp(-i * 0.025))
        return np.array(result)

    def iq(self, s, pos, frame):
        return self.signal(s, pos)


class Predicted(Synth):
    def __init__(self, raw, job, sigma, seed=265):
        super().__init__(seed, noise=sigma * np.sqrt(240 * 22 / 2) / V_PER_COUNT_MV)
        self.raw = raw
        self.job = job
        self.lookup = {}
        for h, j, i, t, a, pos, n, role in job.points():
            if role in ("begin", "probe"):
                q = 0
            self.lookup[(pos + job.takeup, t, a)] = q, h
            if role == "begin":
                self.lookup[(pos + job.takeup, 0, 0)] = 0, h
            q += 1
        self.last = 0
        self.p = 0

    def iq(self, s, pos, frame):
        q, h = self.lookup[(pos, s.t, s.a)]
        if pos != self.last:
            self.p = 0
            self.last = pos
        if not s.t and not s.a and self.p < 2 * self.job.plan.ref:
            q = 0
        self.p += 1
        return self.raw[h, q] * (1 - s.phase) * np.exp(0.71j) / V_PER_COUNT_MV


if __name__ == "__main__":
    w = Wire(Synth())
    job = Job(PLANS["volume"], Cal(), 1539559, 41, pilot=24)
    with tempfile.TemporaryDirectory() as tmp, w.timing():
        print(capture(job, Path(tmp) / "capture", "TEST", link=w, covered=True)[0])
        print(replay(Path(tmp) / "capture")[1], w.log)
