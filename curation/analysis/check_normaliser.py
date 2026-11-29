"""Observation-normaliser check (audit S11): brax divides each observation channel by its running std with a floor of
1e-6 and no clip, so a channel that never moved in a run's training clips would be blown up at test time. Reads each
run's final checkpoint (params[0], CPU only) and lists actor channels whose std is below --tol.

  cd Open_Duck_Playground && CUDA_VISIBLE_DEVICES= .venv/bin/python \
      ../open-duck-curation/curation/analysis/check_normaliser.py --runs ../runs/cv9_* --out normaliser.json
"""

import argparse
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "eval"))
sys.path.insert(0, os.getcwd())
JOINTS = ["l_hip_yaw", "l_hip_roll", "l_hip_pitch", "l_knee", "l_ankle", "neck_pitch", "head_pitch", "head_yaw",
          "head_roll", "r_hip_yaw", "r_hip_roll", "r_hip_pitch", "r_knee", "r_ankle"]
# actor observation layout (tracking.py _get_obs): 152 channels
LAYOUT = ([("gyro", 3), ("acc", 3), ("q", 14), ("qd", 14), ("act-1", 14), ("act-2", 14), ("act-3", 14),
           ("motor_target", 14), ("contact", 2), ("ref_q", 14)] + [(f"ref_q+{p}", 14) for p in (5, 10, 20)]
          + [("ref_lin_xy", 2), ("ref_yaw_rate", 1), ("ref_height", 1)])


def names():
    out = []
    for g, n in LAYOUT:
        out += [f"{g}:{JOINTS[i]}" if n == 14 else f"{g}:{i}" for i in range(n)]
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", nargs="+", required=True)
    p.add_argument("--tol", type=float, default=1e-3)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    from eval_clips import restore_params
    sys.path.insert(0, os.path.join(HERE, "..", "study"))
    nm = names()
    assert len(nm) == 152
    res = {}
    for run in sorted(a.runs):
        cks = [x for x in os.listdir(run) if x[:4].isdigit() and not x.endswith(".onnx")]
        if not cks:
            continue
        ck = os.path.join(run, max(cks, key=lambda x: int(x.rsplit("_", 1)[1])))
        try:
            norm = restore_params(ck)[0]
        except Exception as e:  # noqa: BLE001
            res[os.path.basename(run)] = {"error": str(e)[:200]}
            continue
        std = norm["std"] if isinstance(norm, dict) else norm.std
        std = np.asarray(std["state"] if isinstance(std, dict) else std).reshape(-1)[:152]
        low = {nm[i]: float(std[i]) for i in np.flatnonzero(std < a.tol)}
        ref = std[[i for i, n in enumerate(nm) if n.startswith("ref_")]]
        res[os.path.basename(run)] = {"min_std": float(std.min()), "min_ref_std": float(ref.min()), "below_tol": low}
        print(f"{os.path.basename(run):40s} min std {std.min():.2e}  min ref std {ref.min():.2e}  below {a.tol:g}: "
              f"{', '.join(low) or '-'}")
    json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
