"""Same object, same analytic magnet pack. Compare the archived overnight
sequence with the new one. The earlier solver uses transverse spoiling
between shots and a single echo. These are model comparisons only.
"""

from mm_study import OUT, capillaries, echo, json, np, save_json
from unittest.mock import patch
from imaging import Grid, reconstruct
from scipy.optimize import brentq


def original(lab):
    g = Grid(angles=16, radial=13, axial=15, fov=20)
    tau = 1800
    kx, ky, kz = g.coordinates(tau)
    f2 = (kx * kx + ky * ky)[:, None, :] + kz[None, :, None] ** 2

    def widths(sigma):
        def peak(axis, p):
            k = np.exp(
                -2j * np.pi * (p * axis + kz[None, :, None] * g.axial_origin)
                - 2 * np.pi**2 * sigma**2 * f2
            )
            return abs(reconstruct(k, g, tau, n=1, window=0.73)[7, 0, 0])

        return [
            float(2 * brentq(lambda p: peak(a, p) - peak(a, 0) / 2, 0, 3))
            for a in (kx[:, None, :], ky[:, None, :], kz[None, :, None])
        ]

    obj = capillaries(length=8.0, axis="z")
    with patch.object(echo, "specimen", lambda name, pitch: obj):
        k, kn, m = echo.simulate(lab, "three channels", g, tau, 6, 0.75, 41, 170, True, 0.26, 626)
    clean, noisy = [reconstruct(a, g, tau, n=201, window=0.73)[7].real for a in (k, kn)]
    result = dict(
        origin="simulated",
        note=__doc__,
        v1_overnight=m,
        angular_window=0.73,
        unsmoothed_FWHM_mm=widths(0.0),
        blur_sigma_0p55_FWHM_mm=widths(0.55),
        projection="Central z plane, signed and no Gaussian smoothing. Noise-free plot uses exact simulated references.",
        median_reference_snr=float(m["central_SNR_median"]),
    )
    save_json(OUT / "comparison.json", result)
    np.savez_compressed(
        OUT / "v1-overnight.npz",
        signed=noisy,
        clean=clean,
        kspace=kn,
        ideal=k,
        metadata=json.dumps(result),
    )
    return result


if __name__ == "__main__":
    print(original(echo.Laboratory()))
