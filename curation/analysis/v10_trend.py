"""Dose-ladder secondary analysis (PREREG v3 amendment 2026-11-29b, written before the k = 3 and k = 7 results): for
each dose k (aliased copies per clean clip), harm_k = mean e(v10a_k) - mean e(v10 clean) with a 95% interval that adds
seed noise to the clip bootstrap, and the least-squares slope of harm_k on k with the same two noise sources.

Seed noise: every run is one seed, so each condition mean carries sigma_seed (Phase 1's pooled estimate, from
recheck.py: val 0.0139, test 0.0069). harm_k carries 2 sigma^2; the slope b = sum w_k harm_k (w_k = (k - kbar) /
sum (k - kbar)^2) carries sigma^2 sum w_k^2, since the shared clean run cancels (sum w_k = 0).
A monotone trend is shown if the slope's interval is above 0 and harm_1 <= harm_3 <= harm_7.

  python3 curation/analysis/v10_trend.py
"""

import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
F = os.path.join(HERE, "..", "..", "results", "cv9", "followup")
DOSES = (1, 3, 7)
SIGMA = json.load(open(os.path.join(F, "..", "recheck.json")))["seed_noise"]
B, Z95 = 10_000, 1.959964


def main():
    res = {"doses": list(DOSES), "sigma_seed": {s: SIGMA[s]["sigma_seed"] for s in ("val", "test")}}
    rng = np.random.default_rng(0)
    for sp in ("val", "test"):
        load = lambda arm: json.load(open(os.path.join(F, sp, f"v10_{arm}_s0.json")))["clips"]  # noqa: E731
        ref = load("clean")
        ids = sorted(ref)
        d = np.array([[load(f"a{k}")[i]["score"] - ref[i]["score"] for i in ids] for k in DOSES])  # (doses, clips)
        sig = SIGMA[sp]["sigma_seed"]
        harm = d.mean(1)
        draws = rng.integers(0, len(ids), size=(B, len(ids)))
        boot = d[:, draws].mean(-1)  # (doses, B), paired clip resampling
        kk = np.array(DOSES, float)
        w = (kk - kk.mean()) / np.sum((kk - kk.mean()) ** 2)
        slope, slope_boot = float(w @ harm), w @ boot
        se_slope = (slope_boot.var(ddof=1) + sig ** 2 * np.sum(w ** 2)) ** 0.5
        out = {}
        for j, k in enumerate(DOSES):
            se = (boot[j].var(ddof=1) + 2 * sig ** 2) ** 0.5
            out[f"k{k}"] = {"harm": round(float(harm[j]), 4), "ci95": [round(float(harm[j] - Z95 * se), 4),
                                                                    round(float(harm[j] + Z95 * se), 4)]}
        lo = slope - Z95 * se_slope
        out["slope_per_copy"] = {"b": round(slope, 5), "ci95": [round(lo, 5), round(slope + Z95 * se_slope, 5)]}
        out["monotone_trend"] = bool(lo > 0 and harm[0] <= harm[1] <= harm[2])
        res[sp] = out
        print(sp, json.dumps(out))
    json.dump(res, open(os.path.join(F, "v10_trend.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
