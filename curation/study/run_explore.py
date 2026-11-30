"""X1 (docs/EXPLORATION.md): A = good clips, V = good + impossible versions of them, D = good + impossible different
motions; checkpoints every 3.6M steps, READ of them scored on the good val and test clips of clips_x1, and the share of training steps per group
at three checkpoints of V and D.

  OPENDUCK_ROOT=<dir> python3 run_explore.py --gpus 1 2
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_study as rs  # noqa: E402


NUM_EVALS = 57  # a checkpoint every 22 x 163,840 = 3.6M steps (Phase 1: 15, every 14.4M)
# scored stages, in 3.6M-step units: dense early, where practice is scarce; i and 3i are both in it for i up to 18, so a
# good-only run can be read beside a run with three times the steps
READ = (1, 2, 3, 4, 6, 8, 9, 12, 16, 18, 24, 27, 36, 48, 54, 56)


def checkpoints(run):
    d = os.path.join(rs.RUNS, run)
    c = {int(x.rsplit("_", 1)[1]): os.path.join(d, x) for x in os.listdir(d) if x[:4].isdigit() and not x.endswith(".onnx")}
    return [(s, c[s]) for s in sorted(c) if s > 0]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--gpus", type=int, nargs="+", required=True)
    p.add_argument("--steps", type=int, default=200_000_000)
    a = p.parse_args()
    lib = os.path.join(rs.C, "data", "clips_x1")
    rs.OUT = OUT = os.path.join(rs.C, "results", "x1")
    os.makedirs(os.path.join(OUT, "launch"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "eval"), exist_ok=True)
    rs.a = argparse.Namespace(lib=lib)
    S = rs.Scheduler(a.gpus)
    runs = {r: r for r in ("A", "V", "D")}
    names = [S.submit(f"x1_{r}_s0", a.steps, prio=0, seed=0, clips=os.path.join(lib, f"{ids}.json"),
                      env={"CURATION_LIBRARY": lib, "TRACKING_OVERRIDES": json.dumps(rs.V4),
                           "PPO_OVERRIDES_JSON": json.dumps({"seed": 0, "num_evals": NUM_EVALS})}) for r, ids in runs.items()]
    S.wait_for(names)
    jobs = [(r, s, ck) for r in runs for k, (s, ck) in enumerate(checkpoints(f"x1_{r}_s0"), 1) if k in READ]

    def env(g):
        return dict(os.environ, CUDA_VISIBLE_DEVICES=str(g), XLA_PYTHON_CLIENT_PREALLOCATE="false", CURATION_LIBRARY=lib)

    def worker(k):
        for r, s, ck in jobs[k::len(a.gpus)]:
            out = os.path.join(OUT, "eval", f"{r}_{s}.json")
            if not os.path.exists(out):
                x = subprocess.run([rs.PY, os.path.join(rs.C, "curation/eval/eval_clips.py"), "--ckpt", ck, "--clips",
                                    os.path.join(lib, "eval.json"), "--rollouts", "10", "--out", out], cwd=rs.PG,
                                   env=env(a.gpus[k]), capture_output=True, text=True)
                rs.log(f"eval {r} {s}" if x.returncode == 0 else f"EVAL FAILED {r} {s}: {x.stderr[-400:]}")

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(len(a.gpus)) as ex:
        list(ex.map(worker, range(len(a.gpus))))
    for r in ("V", "D"):
        ck = checkpoints(f"x1_{r}_s0")
        for st, c in (ck[i - 1] for i in (1, 3, 9, 27, len(ck))):
            x = subprocess.run([rs.PY, os.path.join(rs.C, "curation/analysis/step_share.py"), "--ckpt", c, "--groups",
                                os.path.join(lib, "groups.json"), "--out", os.path.join(OUT, f"share_{r}_{st}.json")], cwd=rs.PG,
                               env=dict(env(a.gpus[0]), CURATION_CLIPS=os.path.join(lib, f"{r}.json")), capture_output=True, text=True)
            rs.log(f"step share {r} {st}" if x.returncode == 0 else f"STEP SHARE FAILED {r} {st}: {x.stderr[-400:]}")
    rs.log("X1 DONE")


if __name__ == "__main__":
    main()
