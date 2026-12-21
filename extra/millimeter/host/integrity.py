"""Reference and drift checks. Evidence to repeat, never identification of MR."""

from __future__ import annotations
import numpy as np
from combine import reduce_train
from train import EARLY_LATE


def reference(samples, p):
    """samples[pair,phase,early/late/centre,echo], spatial (negative-frequency) convention."""
    z = np.asarray(samples, dtype=complex)
    if z.shape != (len(z), 2, 3, p.echoes) or len(z) < 4 or not np.isfinite(z).all():
        raise ValueError("Bad reference data")
    n = len(z)
    diff = reduce_train(0.5 * (z[:, 0] - z[:, 1]), p)
    cm = reduce_train(0.5 * (z[:, 0] + z[:, 1]), p)
    v = diff.mean(axis=0)
    se = np.maximum(np.std(diff, axis=0, ddof=1) / np.sqrt(n), 1e-10)
    r = v[0] * v[1].conj()
    conv = 1e6 / (2 * np.pi * EARLY_LATE)
    leave = (n * v - diff) / (n - 1)
    d = leave[:, 0] * leave[:, 1].conj()
    error = conv * np.sqrt((n - 1) / n * np.sum(np.angle(d * r.conjugate()) ** 2))
    freq = np.angle(r) * conv
    amp = abs(v[2])
    cmratio = abs(cm[:, 2].mean()) / max(amp, 1e-9)
    snr = amp / se[2]
    flags = []
    if amp < 1.0e-6 or snr < 3.0 or se[2] <= 1.0e-9:
        flags.append("weak or non-varying reference")
    if cmratio > 1.3:
        flags.append("large common-mode pickup")
    if abs(freq) > 1800 or error > 1100:
        flags.append("check resonance and drift")
    return dict(
        amplitude_mV=float(amp),
        phase_rad=float(np.angle(v[2])),
        complex_SE_mV=float(se[2]),
        complex_snr=float(snr),
        common_ratio=float(cmratio),
        offset_Hz=float(freq),
        offset_SE_Hz=float(error),
        flags=flags,
    )


def bracket(start, end):
    delta = np.angle(np.exp(1j * (end["phase_rad"] - start["phase_rad"])))
    ratio = end["amplitude_mV"] / max(start["amplitude_mV"], 1e-10)
    shift = end["offset_Hz"] - start["offset_Hz"]
    se = np.hypot(end["offset_SE_Hz"], start["offset_SE_Hz"])
    flags = []
    if abs(delta) > 0.82:
        flags.append("reference phase changed")
    if not 0.48 <= ratio <= 2.08:
        flags.append("reference amplitude changed")
    if abs(shift) > max(950.0, 3.5 * se):
        flags.append("large carrier shift")
    return dict(delta_rad=float(delta), ratio=float(ratio), drift_Hz=float(shift), flags=flags)


def compare(dry, wet):
    """Paired blank and phantom probe test. Each array has the reference shape."""
    if dry.shape != wet.shape or len(dry) < 16:
        raise ValueError("Need matching probes with at least 16 pairs")
    from encoding import polarities

    # Deliberately use equal weights in this independent repeatability check.
    sign = polarities(dry.shape[-1])
    v, b = [np.mean((x[:, 0, 2] - x[:, 1, 2]) * sign * 0.5, axis=-1) for x in (wet, dry)]
    y = v.mean() - b.mean()
    err = lambda z: np.std(z, ddof=1) / np.sqrt(len(z))
    s = np.hypot(err(v), err(b))
    ratio = abs(y) / max(s, 1e-12)
    flags = []
    if ratio < 5 or min(err(v), err(b)) < 1e-9:
        flags.append("wet minus blank is weak or has no independent variation")
    if abs(b.mean()) > 3.5 * err(b) or abs(b.mean()) > 0.3 * abs(y):
        flags.append("blank responds")
    if min((z.mean() * y.conjugate()).real for z in np.array_split(v - b, 2)) <= 0:
        flags.append("inconsistent halves")
    return dict(
        wet_minus_blank_mV=float(abs(y)),
        complex_SE_mV=float(s),
        ratio=float(ratio),
        blank_mV=float(abs(b.mean())),
        flags=flags,
    )
