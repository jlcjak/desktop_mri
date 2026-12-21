"""Combine phase-cycled complex train measurements into a k-space grid."""

from __future__ import annotations
import numpy as np
from encoding import polarities, SPACING
from functools import lru_cache


def echo_weights(p):
    w = np.exp(-np.arange(p.echoes) * SPACING / 80000.0)
    return w / w.sum()


def reduce_train(v, p):
    return np.sum(v * echo_weights(p) * polarities(p.echoes), axis=-1)


def references(raw, p):
    return reduce_train(raw[..., [0, -1], :], p)


@lru_cache(maxsize=128)
def order_indices(p, c):
    out = []
    for h, j, i, t, a, pos, n, role in p.order(c):
        if h or role == "end":
            break
        out.append(j * p.nr + i)
    if len(set(out)) != p.nr * p.nz:
        raise ValueError("Missing or duplicated spatial samples")
    return np.array(out)


def reorder(y, p, c):
    if y.shape[-2:] != (p.angles, p.nr * p.nz + 1):
        raise ValueError("Unexpected dimensions")
    k = np.empty(y.shape[:-1] + (p.nr * p.nz,), dtype=y.dtype)
    ix = order_indices(p, c)
    k[..., ix] = y[..., :-1]
    k[..., ix[0]] = 0.5 * (y[..., 0] + y[..., -1])
    return k.reshape(y.shape[:-2] + p.shape)


def assemble(raw, p, c, align=True):
    """raw[...,h,q,e] in complex mV, positive-minus-negative divided by two.
    Align a constant RF phase for each angle from its own two references.
    Conjugate alternate echoes in that frame. Do not use any phantom data.
    """
    if raw.shape[-3:] != (p.angles, p.nr * p.nz + 1, p.echoes) or not np.isfinite(raw).all():
        raise ValueError("Bad train array")
    r = references(raw, p).mean(axis=-1)
    phase = np.angle(r) if align else (np.pi / 2) * np.ones_like(r.real)
    rot = np.exp(-1j * phase[..., None])
    sign = polarities(p.echoes) * echo_weights(p)
    even = np.einsum("...i,i->...", raw[..., 0::2], sign[0::2])
    odd = np.einsum("...i,i->...", raw[..., 1::2], sign[1::2])
    return reorder(even * rot + (odd * rot).conj(), p, c)
