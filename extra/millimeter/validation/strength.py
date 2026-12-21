"""Field strength and tuning sensitivity for the baseline graded supply study.
No component change. Reference geometry and clearance still require measurement.
"""

from mm_study import (
    Conditions,
    OUT,
    PLANS,
    argparse,
    calibrate,
    capillaries,
    echo,
    json,
    run,
    save_json,
    target,
)
from repeat import series
from forward import chain
import copy


def study(lab, cuda):
    original = json.loads((echo.out / "grade.json").read_text())
    out = dict(
        description=__doc__,
        method="Same fixed field-error pattern scaled by the ideal central frequency ratio. The dimension contribution is approximated by a global scaling. Nearest nominal capacitor bank and rounded pulse widths. No RF interference or mechanical changes included. Calibration refitted before each case. Conditional on the original analog model.",
        hardware_study="extra/engineering/results/grade.json",
        scenarios=[],
    )
    for r in [original["reference"], *original["graded"]]:
        f = copy.copy(lab)
        ratio = r["proton_Hz"] / original["reference"]["proton_Hz"]
        f.f = lab.f * ratio
        f.centres = lab.centres * ratio
        gain = chain(f.centres[1])
        o = dict(
            edge_mm=r["edge_mm"],
            remanence_T=r["br_T"],
            nominal_field_mT=r["field_mT"],
            perturbed_frequency_Hz=float(f.centres[1]),
            predicted_first_width_us=round(gain["t90_us"]),
            resonant_Vpk=float(gain["tx_tank_V_peak"]),
            snr_per_mL_50us=float(gain["snr_ml_50us"]),
            restrained_interface_N=r["highest_interface_N"],
        )
        env = Conditions(width=o["predicted_first_width_us"])
        c, ev = calibrate(f, cuda, env)
        for tag in ("detail", "volume", "deep"):
            p = PLANS[tag]
            kind = "z" if p.angles == 1 else "x"
            s = capillaries(length=8.0, **target(kind))
            a, sd = run(f, s, p, c, env, cuda=cuda)
            o[tag] = series(a, sd, p, c, kind, seed=940745, n=192)
        print(
            o["edge_mm"],
            o["remanence_T"],
            o["predicted_first_width_us"],
            *[o[tag]["all_with_reference_approx"] for tag in ("detail", "volume", "deep")],
            flush=True,
        )
        out["scenarios"].append(o)
    save_json(OUT / "strength.json", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    study(echo.Laboratory(), parser.parse_args().cuda)
