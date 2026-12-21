"""USB operator for the mm-2 firmware. No discovery, arming or power on import."""

from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
import sys
import zlib
import re
from pathlib import Path
import numpy as np
from encoding import CLOCK, ADC, FIRST, PHASE, MAX_ECHO, SPACING, PRE, POST, SPAN, MAX_DELAY

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "console"))
from instrument import Device, InstrumentError, spatial_iq

V_PER_COUNT_MV = 1657.5 / 256.0  # nominal ADC span. Verify references on the bench.
EARLY_LATE = 120
CAPS = [
    "MM",
    "2",
    str(MAX_ECHO),
    str(SPACING),
    str(PRE),
    str(POST),
    "".join(map(str, PHASE[:8])),
    "250000",
]


@dataclass(frozen=True)
class Train:
    hz: int
    width: int
    tau: int
    t: int
    a: int
    phase: int
    echoes: int

    @property
    def step(self):
        return ((self.hz << 32) + CLOCK // 2) // CLOCK

    @property
    def centre(self):
        return FIRST + 2 * self.tau

    @property
    def first(self):
        return (self.centre - PRE) * ADC

    @property
    def n(self):
        return (PRE + POST) * ADC * self.echoes

    def command(self):
        v = (self.hz, self.width, self.tau, self.t, self.a, self.phase, self.echoes)
        if any(type(x) is not int for x in v) or not (
            1_100_000 <= self.hz <= 2_000_000
            and 20 <= self.width <= 60
            and 1500 <= self.tau <= MAX_DELAY
            and max(abs(self.t), abs(self.a)) <= self.tau - 420
            and self.phase in (0, 2)
            and self.echoes in (1, 4, 8, 16, 24)
        ):
            raise ValueError(f"Outside train limits {self!r}")
        return "TRAIN " + " ".join(str(x) for x in v)


@lru_cache(maxsize=32)
def demodulator(step, span, shift):
    if not (32 <= span <= 2 * min(PRE, POST) - 2 and abs(shift) + span / 2 < min(PRE, POST)):
        raise ValueError("Demodulation window outside captured samples")
    t = (np.arange((PRE + POST) * ADC) - 2.5) / ADC - PRE + 0.0015
    k = np.flatnonzero(abs(t - shift) <= span / 2)
    a = t[k] * (2j * np.pi * 1e-6 * step * CLOCK / 2**32)
    lo = np.exp(a)
    coef = np.linalg.pinv(np.column_stack([lo.real, -lo.imag, np.ones(len(k))]))
    return slice(k[0], k[-1] + 1), coef[0] + 1j * coef[1]


@dataclass
class Echoes:
    shot: Train
    number: int
    peak: int
    stamp: int
    crc: int
    samples: np.ndarray

    @property
    def clipped(self):
        # One saturated window must not be hidden by averaging over the train.
        return float(np.mean((self.samples <= 1) | (self.samples >= 254), axis=1).max())

    def measure(self, span=SPAN, shift=0):
        """Return spatial I/Q in mV for each echo. One coherent oscillator."""
        k, w = demodulator(self.shot.step, span, shift)
        dc_fit = np.einsum("ij,j->i", self.samples[:, k], w, optimize=False)
        t = self.shot.centre + SPACING * np.arange(self.shot.echoes)
        rot = np.exp(-2j * np.pi * 1e-6 * self.shot.step * (CLOCK / 2**32) * t)
        return spatial_iq(dc_fit * rot) * V_PER_COUNT_MV

    def triplet(self):
        if self.shot.t or self.shot.a:
            raise ValueError("Use a zero-gradient reference")
        return np.stack(
            [self.measure(104, d) for d in (-EARLY_LATE / 2, EARLY_LATE / 2)] + [self.measure()]
        )


def decode(s, seq, peak, stamp, crc, raw, previous):
    if not 0 <= seq <= 0xFFFFFFFF or not 0 <= stamp <= 0xFFFFFFFF:
        raise InstrumentError("Invalid frame or timer value")
    if previous is not None and seq != ((previous + 1) & 0xFFFFFFFF):
        raise InstrumentError("Missing or repeated frame")
    if not 0 <= peak < 3850:
        raise InstrumentError("Check detector, RF drive and tank voltage with power removed")
    if len(raw) != s.n or zlib.crc32(raw) != crc:
        raise InstrumentError("Damaged or incomplete raw data")
    f = Echoes(s, seq, peak, stamp, crc, np.frombuffer(raw, "u1").reshape(s.echoes, -1))
    if f.clipped > 0.002:
        raise InstrumentError("More than 0.2% clipped samples in at least one echo")
    return f


class Console(Device):
    def __init__(self, port, **kw):
        super().__init__(port, **kw)
        try:
            if self._line("CAPS") != CAPS:
                raise InstrumentError("Need matching mm-2 firmware. Stopped before arming.")
        except BaseException:
            self.io.close()
            raise

    def train(self, s):
        msg = s.command()
        self._arm()
        try:
            row = self._line(msg)
            if len(row) != 14 or row[0] != "ECHOES" or not re.fullmatch("[0-9a-f]{8}", row[-1]):
                raise InstrumentError("Unexpected packet header")
            seq, n, first, centre, step, peak, stamp, width, t, a, phase, ne = map(int, row[1:-1])
            if (n, first, centre, step, width, t, a, phase, ne) != (
                s.n,
                s.first,
                s.centre,
                s.step,
                s.width,
                s.t,
                s.a,
                s.phase,
                s.echoes,
            ):
                raise InstrumentError("The command and pulse or timing metadata disagree")
            raw = self.io.read(n)
            if self.io.read(1) != b"\n":
                raise InstrumentError("Packet boundary lost")
            f = decode(s, seq, peak, stamp, int(row[-1], 16), raw, self.prev_frame)
            self.prev_frame = seq
            return f
        except BaseException:
            self.expires = 0
            try:
                self.off()
            except Exception:
                pass
            raise
