"""Encoding and reconstruction for the v2 desktop demonstrator. Lengths in mm."""

from __future__ import annotations
from dataclasses import dataclass, asdict
import numpy as np
import math

GAMMA = 42_577_478.0
ADC = 22
CLOCK = 132_000_000
FIRST = 256
SPAN = 240
PRE, POST = 140, 140
SPACING = 1400
MAX_DELAY = 4000
PHASE = (1, 1, 0, 1, 0, 0, 1, 0) * 3
MAX_ECHO = len(PHASE)


def polarities(n):
    """Sign for magnetization along +Y at the centre of each echo."""
    c = [1]
    for q in PHASE[1:n]:
        c.append(c[-1] * (1 if q % 2 else -1))
    return np.array(c)


@dataclass(frozen=True)
class Cal:
    # First-order central model values, not measurements.
    gt: float = -6.46
    gx: float = 0.347
    ga: float = 7.85
    off_t: float = 0.0
    off_a: float = 1.06
    steps: float = 4075.77
    direction: int = 1

    def validate(self):
        if not (
            all(math.isfinite(q) for q in asdict(self).values())
            and -9 <= self.gt <= -4
            and abs(self.gx) < 1
            and 4 <= self.ga <= 11
            and abs(self.off_a) < 3
            and abs(self.off_t) < 2
            and 3500 <= self.steps <= 4600
            and type(self.direction) is int
            and self.direction in (-1, 1)
        ):
            raise ValueError("Check signed gradient calibration, origin and motion.")
        return self


@dataclass(frozen=True)
class Plan:
    angles: int
    nr: int
    nz: int
    fov: float
    fovz: float
    tau: int
    pairs: int
    ref: int
    tr: float = 0.30
    echoes: int = 24
    taper: float = 0.56

    @property
    def shape(self):
        return (self.angles, self.nz, self.nr)

    @property
    def shots(self):
        return 2 * self.angles * ((self.nr * self.nz - 1) * self.pairs + 2 * self.ref)

    @property
    def minutes(self):
        return self.shots * self.tr / 60

    @property
    def seconds(self):
        return self.shots * self.tr + 5 * self.angles

    @property
    def bytes(self):
        return self.shots * self.echoes * (PRE + POST) * ADC

    def pulses(self, c):
        c.validate()
        if any(
            type(x) is not int
            for x in (self.angles, self.nr, self.nz, self.tau, self.pairs, self.ref, self.echoes)
        ):
            raise ValueError("Integer measurements, pulse delays and repeat counts required")
        if not (
            1 <= self.angles <= 80
            and 3 <= self.nr <= 65
            and 1 <= self.nz <= 65
            and self.nr % 2
            and self.nz % 2
            and 5 <= self.fov <= 40
            and 5 <= self.fovz <= 40
            and 1500 <= self.tau <= MAX_DELAY
            and self.echoes in (1, 4, 8, 16, 24)
            and 4 <= self.pairs <= 256
            and 4 <= self.ref <= 1024
            and 0.25 <= self.tr <= 5
            and 0 <= self.taper <= 1
        ):
            raise ValueError("Invalid scan geometry or timing")

        def t(n, f, g):
            # Approximate impulse lost during the finite rise and clamp decay.
            v = (np.arange(n) - n // 2) * 1e12 / (GAMMA * g * f)
            return np.rint(v + 0.70 * np.sign(v)).astype(int)

        a = t(self.nr, self.fov, c.gt)
        b = t(self.nz, self.fovz, c.ga)
        if max(abs(a).max(), abs(b).max()) > self.tau - 420:
            raise ValueError(
                "Encoding exceeds the pulse window. Recheck the gradients or enlarge the field."
            )
        pos = np.rint(np.arange(self.angles) * c.steps / (2 * self.angles)).astype(int)
        return a, b, pos

    def order(self, c):
        a, b, v = self.pulses(c)
        points = sorted(
            [(j, i) for i in range(len(a)) for j in range(len(b)) if a[i] or b[j]],
            key=lambda q: (a[q[1]] ** 2 + b[q[0]] ** 2, q),
        )
        for h, pos in enumerate(v):
            # First and last measurement at exactly zero gradient. Adjacent +k/-k.
            yield h, self.nz // 2, self.nr // 2, 0, 0, int(pos), self.ref, "begin"
            for j, i in points:
                yield h, j, i, int(a[i]), int(b[j]), int(pos), self.pairs, "point"
            yield h, self.nz // 2, self.nr // 2, 0, 0, int(pos), self.ref, "end"


PLANS = {
    "cal": Plan(1, 7, 7, 12.0, 12.0, 3300, 8, 128),
    "scout": Plan(1, 15, 15, 10.4, 10.4, 3300, 6, 96),
    "detail": Plan(1, 15, 15, 10.4, 10.4, 3300, 32, 144),
    "water": Plan(1, 15, 15, 10.4, 10.4, 3300, 16, 128, tr=1.75),
    "plant": Plan(1, 15, 15, 10.4, 10.4, 3300, 20, 256, tr=0.6),
    "end": Plan(22, 17, 1, 10.4, 14.4, 3700, 18, 96),
    "slices": Plan(18, 17, 11, 10.4, 14.4, 3700, 12, 144),
    "volume": Plan(18, 17, 21, 10.4, 14.4, 3700, 7, 80),
    "wide-side": Plan(1, 21, 21, 14.4, 14.4, 3750, 16, 128),
    "wide": Plan(23, 23, 21, 14.4, 14.4, 3750, 4, 80),
    "deep": Plan(18, 17, 21, 10.4, 14.4, 3700, 14, 144),
}


def coords(plan, c):
    tx, az, pos = plan.pulses(c)
    theta = c.direction * 2 * np.pi * pos / c.steps
    kt = (tx - 0.70 * np.sign(tx)) * GAMMA * 1e-12
    kz = (az - 0.68 * np.sign(az)) * GAMMA * c.ga * 1e-12
    kx = (c.gt * np.sin(theta) + c.gx * np.cos(theta))[:, None] * kt
    ky = (c.gt * np.cos(theta) - c.gx * np.sin(theta))[:, None] * kt
    return kx, ky, kz, kt * c.gt


def viewspace(k, plan, c):
    if k.shape != plan.shape or not np.isfinite(k).all():
        raise ValueError("Invalid spatial data")
    kx, ky, kz, t = coords(plan, c)
    return k * np.exp(2j * np.pi * (t * c.off_t + kz[:, None] * c.off_a))


def axis(size, width):
    return (np.arange(size) - size // 2) * width / size


def linear(k, plan, c, n=81, nz=81, weight=None):
    """Direct Fourier sum at display sample locations. No sharpening or shape prior."""
    kx, ky, kz, t = coords(plan, c)
    y = viewspace(k, plan, c)
    w = plan.taper if weight is None else weight

    def taper(m):
        return (1 - w) + w * np.hanning(m + 2)[1:-1]

    z = axis(nz if plan.nz > 1 else 1, plan.fovz)
    x = axis(n, plan.fov)
    Z = np.exp(2j * np.pi * z[:, None] * kz) * taper(plan.nz)
    P = Z @ y.transpose(1, 0, 2).reshape(plan.nz, -1)
    if plan.angles == 1:
        X = np.exp(2j * np.pi * x[:, None] * t * np.hypot(c.gt, c.gx) / abs(c.gt)) * taper(plan.nr)
        return ((P @ X.T) / taper(plan.nr).sum() / taper(plan.nz).sum())[:, None, :]
    r = abs(np.arange(plan.nr) - plan.nr // 2).astype(float)
    r[plan.nr // 2] = 0.25
    r *= taper(plan.nr)
    xx, yy = np.meshgrid(x, x)
    v = 0
    for j in range(0, plan.angles, 4):
        sl = slice(j, j + 4)
        X = np.exp(2j * np.pi * (kx[sl, :, None] * xx.ravel() + ky[sl, :, None] * yy.ravel()))
        v = v + (P.reshape(len(z), plan.angles, plan.nr)[:, sl] * r).reshape(
            len(z), -1
        ) @ X.reshape(-1, n * n)
    return v.reshape(len(z), n, n) / (r.sum() * taper(plan.nz).sum() * plan.angles)
