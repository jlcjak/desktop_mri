"""Independent dimensional evidence from a calibrated optical survey.
The software never measures the test object from its own reconstruction.
"""

import csv
from pathlib import Path
import math

COLUMNS = ("feature", "left_mm", "right_mm", "edge_error_mm")


def read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        if tuple(rows.fieldnames or ()) != COLUMNS:
            raise ValueError("Use the edge-survey.csv header unchanged")
        data = list(rows)
    if len(data) != 3 or [r["feature"] for r in data] != ["1", "2", "3"]:
        raise ValueError("Survey three features, in increasing order")
    result = []
    gaps = []
    pitch = []
    for row in data:
        if None in row or not all(row.values()):
            raise ValueError("Complete the survey using independently measured edge positions")
        l, r, e = map(float, (row["left_mm"], row["right_mm"], row["edge_error_mm"]))
        if not (
            all(math.isfinite(x) for x in (l, r, e)) and e > 0 and -4 < l < r < 4 and r - l > 2 * e
        ):
            raise ValueError(
                "Each feature needs two distinct edges and a positive error bound in mm"
            )
        x = (l + r) / 2
        if abs(x) >= 3:
            raise ValueError("Feature centres must be inside ±3 mm")
        if result:
            prev = result[-1]
            E = prev["edge_bound_mm"] + e
            gap = l - prev["right_mm"]
            pitch.append(x - prev["centre_mm"])
            if gap <= E or pitch[-1] <= 1.0:
                raise ValueError("Resolve the gaps and check the survey order and spacing")
            gaps.append(dict(mm=gap, lower_mm=gap - E, upper_mm=gap + E))
        result.append(
            dict(
                left_mm=l,
                right_mm=r,
                edge_bound_mm=e,
                centre_mm=x,
                width_mm=r - l,
                lower_mm=r - l - 2 * e,
                upper_mm=r - l + 2 * e,
            )
        )
    widest = max(v["upper_mm"] for v in result)
    gapmax = max(v["upper_mm"] for v in gaps)
    return dict(
        feature_edges=result,
        gaps=gaps,
        pitch_mm=pitch,
        centres_mm=[v["centre_mm"] for v in result],
        width_upper_mm=widest,
        gap_upper_mm=gapmax,
        widths_at_most_1mm=widest <= 1.0 + 1.0e-12,
        gaps_at_most_1mm=gapmax <= 1.0 + 1.0e-12,
        scope="Supplied bounds on the projected edges only. Include optical calibration, perspective, registration error, shape and variation along the liquid column. A nominal 1 mm supplier label cannot prove a 1 mm upper bound. This calculation cannot validate its inputs, imaging, or absolute position.",
    )
