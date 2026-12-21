"""Independent simulation of a known depth-step comparison on whole and split data.
Different random seed from the original full-scan-only depth test. Approximate
reference strength veto. Identical assembly. No position errors in the survey.
"""

import numpy as np
import json
from repeat import series
from mm_study import OUT, Plan, Cal, save_json


def run():
    out = {}
    for mode in ("slices", "volume", "deep"):
        for sample in ("step", "step-reversed", "x"):
            key = mode + "-" + sample
            with np.load(OUT / (key + ".npz"), allow_pickle=False) as data:
                m = json.loads(str(data["metadata"]))
                mean = data["signals_mV"].astype("D")
            sd = m.get("single_echo_mV", m.get("sigma_single_echo_mV"))
            p, c = Plan(**m["plan"]), Cal(**m["cal"])
            row = {}
            for name, order in [("middle toward cap", 1), ("outer pair toward cap", -1)]:
                row[name] = series(mean, sd, p, c, "x", seed=950127, n=256, step_order=order)
            out[key] = row
            print(
                key,
                *[(r["full"], r["all_with_reference_approx"]) for r in row.values()],
                flush=True,
            )
    save_json(OUT / "depth-repeat.json", dict(origin="simulated", method=__doc__, tests=out))


if __name__ == "__main__":
    run()
