"""V2 pulse areas, component dissipation estimates and open measurements.
Uses the previously extracted winding response and first-harmonic estimate.
No claim of driver operation or approval to energize a prototype.
"""

from pathlib import Path
import numpy as np
from forward import echo, chain, OUT
from encoding import PLANS, Cal, SPACING, FIRST, PRE, POST
from plate import energy
import json
import hashlib
from session import save_json

D = Path(__file__).parent
ROOT = D.parents[2]


def audit():
    data = json.loads((OUT / "hardware.json").read_text())
    for name, digest in data["sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Hardware reference changed: " + name)
    rec = data["boards"]["console"]["records"]
    parts = json.loads((D / "ratings.json").read_text())
    for ref, code in dict(
        R17="C25480",
        R22="C4410",
        R23="C4410",
        R51="C25480",
        R54="C7468316",
        U5="C5218775",
        C26="C326940",
        F1="C960026",
    ).items():
        assert rec[ref][2:4] == [parts[code]["mpn"], code]
    assert not any(v["differences"] for v in data["boards"].values())
    for name in ("console", "gradient"):
        spec = json.loads((ROOT / "boards" / name / (name + ".fab.json")).read_text())
        assert spec["options"]["layers"] == 2 and spec["options"]["copper_oz"] == 1
    assert (OUT / "receiver-recovery.json").is_file()
    return len(data["sha256"])


def screen():
    verified = audit()
    r = chain(1536509)
    out = dict(
        checked_digests=verified,
        method="Fitted plate R-L and diode decay. RF resistor uses sinusoidal peak current. R22/R23 series limiter assumes full sinusoid divided equally. First-order values. No nonlinear driver, parasitic, pulse rating, temperature, failure, emissions or electrical safety approval.",
        open_measurements=[
            "Gradient current, voltage and ballast temperature on both polarities and axes",
            "Actual pulse and pulse-train tank, driver and clamp voltages, duty and rise time, return currents and ringing",
            "Supply sag at U5 and simultaneous gradient load, ADC timing, trigger feedthrough, sample and chassis heating",
            "Idle pickup and reversal of phase when excitation changes sign, RF containment and physical guard",
        ],
        v1_us=dict(max_gradient=2180, maximum_width=90, min_TR=100000),
        train_limits_us=dict(
            tau=4000,
            max_gradient=3580,
            gradient_end_before_echo=210,
            earliest_receive_after_gradient=210 - PRE,
            earliest_receive_after_repeat_RF=SPACING // 2 - 60 - PRE,
            detector_tail=90,
            maximum_width=60,
            minimum_TR=250000,
        ),
        rf=dict(
            estimated_tank_Vpeak=r["tx_tank_V_peak"],
            sinusoidal_Apeak=r["tx_A_peak"],
            estimated_90_us=r["t90_us"],
            capacitor_Vdc_rating=100,
            driver_specification="4.5 to 26 V recommended. The application-specific output, including any reverse voltage and 5 V drive behaviour, is unverified. A peak rating at 12 V does not qualify this waveform.",
        ),
        per_axis={},
        presets={},
    )
    for label, ref, lim, tol in [("T", "R51", 1.0, 0.05), ("A", "R54", 2.0, 0.01)]:
        k = echo.plates[label]
        R = k["ballast_ohm"]
        out["per_axis"][label] = dict(
            ref=ref,
            ballast_ohm=R,
            nameplate_W=lim,
            current_A=k["steady_A"],
            upper_model_A=k["strong_A"],
            nominal_during_pulse_W=k["max_ballast_W"],
            upper_during_pulse_W=k["strong_A"] ** 2 * R,
            upper_exceeds_continuous=k["strong_A"] ** 2 * R > lim,
            nameplate_current_A_no_derating=np.sqrt(lim / (R * (1 + tol))),
            decay_us=k["end_after_full_pulse_us"],
            before_earliest_receive_after_decay_us=210 - PRE - k["end_after_full_pulse_us"],
            max_energy_3580us_mJ=float(1000 * R * energy(3580, k)),
        )
    it = echo.plates["T"]
    ia = echo.plates["A"]
    out["both_windings_A"] = dict(
        nominal=it["steady_A"] + ia["steady_A"], upper_model=it["strong_A"] + ia["strong_A"]
    )
    for n, p in PLANS.items():
        t, a, _ = p.pulses(Cal())
        total = 2 * p.angles * (p.pairs * (len(t) * len(a) - 1) + 2 * p.ref)
        assert total == p.shots
        B = {}
        for q, pulse, count in [("T", t, len(a)), ("A", a, len(t))]:
            k = echo.plates[q]
            energy_i = energy(pulse, k)
            total_i = energy_i.sum() * count * p.angles * 2 * p.pairs
            B[q] = dict(
                longest_pulse_us=int(abs(pulse).max()),
                worst_mJ=float(1e3 * max(energy_i) * k["ballast_ohm"]),
                average_ballast_mW=float(total_i * k["ballast_ohm"] * 1e3 / (total * p.tr)),
                average_per_plate_mW=float(total_i * k["plate_ohm"] * 1e3 / (total * p.tr)),
            )
        B["nominal_RF_41us"] = rf(r, 41, p.echoes, p.tr)
        B["longest_RF_60us"] = rf(r, 60, p.echoes, p.tr)
        out["presets"][n] = B
    out["RF_upper_duty"] = rf(r, 60, 24, 0.25)
    out["DAQ"] = dict(
        max_shot_us=FIRST + 2 * 4000 + 23 * SPACING + POST + 90,
        min_train_shot_interval_us=250000,
        peak_buffer_us=42240,
        ica="ADC08100 reads at 22 MS/s. Clocking continues during gaps. The data-sheet minimum conversion rate is 20 MHz typical.",
        payload_MB_s_300ms=24 * (PRE + POST) * 22 / 0.3 / 1e6,
        transfer_min_MB_s_after_longest_sequence_300ms=24
        * (PRE + POST)
        * 22
        / (0.3 - 0.040686)
        / 1e6,
    )
    return out


def rf(gain, w, m, tr):
    ton = w * (2 * m + 1)
    d = 1.0e-6 * ton / tr
    r17 = 2.2 * gain["tx_A_peak"] ** 2 / 2.0
    r22 = gain["tx_tank_V_peak"] ** 2 / (2 * 4 * 1000)
    return dict(
        active_us=ton,
        duty_percent=100 * d,
        R17_W_during=r17,
        R17_average_mW=1e3 * d * r17,
        R22_R23_each_W_during=r22,
        R22_R23_each_average_mW=1e3 * d * r22,
    )


if __name__ == "__main__":
    r = screen()
    save_json(OUT / "loads.json", r)
    print(r["per_axis"], r["presets"]["volume"], r["DAQ"])
