"""Offline comparison of two positive and two control scans on the same surveyed line.
A successful digital check is only one item of bench evidence.
"""

from pathlib import Path
import numpy as np
from session import replay, digest
from calibrate import from_paths
from analysis_mm import triplet_check, probe_check
from dataclasses import replace


def compare_runs(paths, axis, offset, centres, dark=False):
    if len(paths) != 4:
        raise ValueError("Two independent positives, missing middle and uniform control required")
    refs = ["first", "reload", "middle_removed", "uniform"]
    seen = set()
    found = {}
    warnings = []
    for role, folder in zip(refs, paths):
        j, kind, stats, arrays = replay(folder)
        if j.pilot or j.plan.echoes != 24:
            raise ValueError("Expected an image scan with a full echo train")
        if role == "first":
            job = j
            origin = kind
        if origin != kind or job != j:
            raise ValueError("Different settings or run origins")
        sha = digest(Path(folder) / "wire.bin")
        if sha in seen:
            raise ValueError("Duplicate acquisition. Reload and reacquire independently.")
        seen.add(sha)
        line = triplet_check(arrays, j.plan, j.cal, axis, offset, centres, dark=dark)
        accepted = line["pass_all"]
        if stats["flags"]:
            warnings.append(role + " has quality flags")
        if role in ("first", "reload"):
            if not accepted:
                warnings.append(role + " did not pass all three profiles")
        elif any(t["pass_line"] for t in line["scores"].values()):
            warnings.append(role + " produced a false triplet in at least one profile")
        found[role] = dict(raw_sha256=sha, flags=stats["flags"], line=line)
    return job, origin, found, warnings


def review(paths, blank, liquid, placements, axis, offset, centres, dark=False):
    job, kind, found, warnings = compare_runs(paths, axis, offset, centres, dark)
    calibration = from_paths(placements)
    if calibration["origin"] != kind:
        raise ValueError("Use one hardware or emulated origin throughout")
    if job.width != calibration["width"] or job.hz != calibration["hz"]:
        warnings.append("Tuning changed since calibration")
    c = replace(
        job.cal, direction=calibration["cal"]["direction"], steps=calibration["cal"]["steps"]
    )
    if any(
        not np.isclose(getattr(c, k), v, rtol=1.0e-7, atol=1.0e-8)
        for k, v in calibration["cal"].items()
    ):
        warnings.append("Scan coefficients differ from the independent spatial fit")
    pilots = probe_check(blank, liquid)
    test_job, k, stats, arrays = replay(liquid)
    if k != kind:
        raise ValueError("Do not mix simulated and measured results")
    if test_job.hz != job.hz or test_job.width != job.width or test_job.plan != job.plan:
        warnings.append("Recorded probe settings differ from the image run")
    warnings.extend(pilots["hold_reasons"])
    return dict(
        origin=kind,
        positive_and_control_screen=not warnings,
        hold_reasons=warnings,
        calibration=calibration,
        probes=pilots,
        runs=found,
        physical_release=False,
        limitations="Only a signed line at declared coordinates. Review specimen dimensions, actual reload, labels, calibration and echo evidence independently. This program cannot verify which object was inserted or certify physical accuracy, safety or order readiness.",
    )
