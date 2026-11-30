"""Copy a clip library with its keypoints recomputed by forward kinematics as another keypoint set (make_library.
KEYPOINT_SETS) and recorded in the manifest ("keypoint_set"). Every other array and manifest entry is unchanged. Refuses
libraries whose keypoints are not the forward kinematics of their joints (the aliased ones), which this would erase.

  cd Open_Duck_Playground && .venv/bin/python ../open-duck-curation/curation/clips/rekey_keypoints.py --lib <in> --out <out> --set v2
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_library as ml  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--lib", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--set", dest="kp_set", default="v2", choices=sorted(ml.KEYPOINT_SETS))
    a = p.parse_args()
    m, d = ml.load_model()
    qadr = np.array([m.jnt_qposadr[m.actuator_trnid[i, 0]] for i in range(m.nu)])
    lib = np.load(os.path.join(a.lib, "library.npz"))
    man = json.load(open(os.path.join(a.lib, "manifest.json")))
    old, kp = man.get("keypoint_set", "v1"), lib["keypts"].copy()
    for c in man["clips"]:
        i, n = c["index"], c["length"]
        q = lib["q"][i, :n].astype(np.float64)
        assert np.abs(ml.keypoints(m, d, qadr, q, old) - kp[i, :n]).max() < 1e-4, f"{c['id']}: keypoints are not the FK of its joints"
        kp[i, :n] = ml.keypoints(m, d, qadr, q, a.kp_set)
        kp[i, n:] = kp[i, n - 1]
    os.makedirs(a.out, exist_ok=True)
    np.savez_compressed(os.path.join(a.out, "library.npz"), **{k: (kp if k == "keypts" else lib[k]) for k in lib.files})
    json.dump(dict(man, keypoint_set=a.kp_set, rekeyed_from=os.path.basename(os.path.normpath(a.lib))),
              open(os.path.join(a.out, "manifest.json"), "w"), indent=1)
    print(f"{a.out}: {len(man['clips'])} clips, keypoints {old} -> {a.kp_set}")


if __name__ == "__main__":
    main()
