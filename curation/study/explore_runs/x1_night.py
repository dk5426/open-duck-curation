"""Night queue of X1 follow-ups. One worker thread per GPU; each job: train 100M steps (prefix of the 200M schedule, same 3.6M
checkpoint spacing), then score checkpoints UNITS on the 210 ordinary clips. Run on the cluster; appends to x1_night.out."""
import os
import json, os, subprocess, sys, threading, time, datetime
R = os.environ["OPENDUCK_ROOT"]; C = R + "/open-duck-curation"; PG = R + "/Open_Duck_Playground"; LIB = C + "/data/clips_x1"
OUT = R + "/diag/x1_night"; os.makedirs(OUT, exist_ok=True)
PY = PG + "/.venv/bin/python"; UNIT = 3604480; STEPS = 100_000_000; NE = 29
UNITS = [1, 2, 3, 4, 6, 8, 9, 12, 16, 18, 24, 27]
V4 = {"fixes.reset_angvel_body": True, "fixes.vel_at_base": True, "fixes.resample_on_reset": True, "fixes.reset_in_range": True}
JOBS_FILE = R + "/diag/x1_jobs.json"   # [{name, clips (list file), seed}] in priority order; re-read before every pick
def jobs(): return json.loads(os.path.expandvars(open(JOBS_FILE).read()))
def scored(name):
    d = f"{R}/runs/{name}"; cks = {int(x.rsplit("_", 1)[1]) for x in os.listdir(d) if x[:4].isdigit() and not x.endswith(".onnx")} if os.path.isdir(d) else set()
    return all(os.path.exists(f"{OUT}/{name}_{u * UNIT}.json") for u in UNITS if u * UNIT in cks)
lock = threading.Lock(); started = set()
def log(s):
    with lock: open(R + "/x1_night.out", "a").write(datetime.datetime.now().strftime("%m-%d %H:%M:%S ") + s + "\n")
def finished(name):
    f = f"{R}/runs/{name}/launch.txt"; return os.path.exists(f) and "exit rc=0" in open(f).read()
def next_job():
    with lock:
        for j in jobs():
            if j["name"] not in started and not (finished(j["name"]) and scored(j["name"])): started.add(j["name"]); return j
    return None
def train(j, g):
    name = j["name"]; env = dict(os.environ, OPENDUCK_ROOT=R, CURATION_LIBRARY=j.get("lib", LIB), CURATION_CLIPS=j["clips"], TRACKING_OVERRIDES=json.dumps(V4),
                                 PPO_OVERRIDES_JSON=json.dumps({"seed": j["seed"], "num_evals": NE}))
    while True:
        if finished(name): break
        t0 = time.time(); os.makedirs(OUT + "/launch", exist_ok=True)
        rc = subprocess.call([R + "/tools/launch_train.sh", str(g), name, str(STEPS), "--env", "tracking"], env=env, cwd=R,
                             stdout=open(f"{OUT}/launch/{name}.out", "a"), stderr=subprocess.STDOUT)
        if rc == 0 and finished(name): break
        if rc in (2, 3, 4) and not (os.path.exists(f"{R}/runs/{name}/launch.txt") and "start" in open(f"{R}/runs/{name}/launch.txt").read()[-400:] and time.time() - t0 > 300):
            log(f"{name}: GPU {g} busy (rc {rc}), retry in 2 min"); time.sleep(120); continue
        log(f"FAILED {name} rc {rc}"); return False
    json.dump({"learner": "ppo", "tracking_overrides": V4, "clip_weights": None}, open(f"{R}/runs/{name}/learner.json", "w"), indent=1)
    log(f"trained {name} (GPU {g})"); return True
def score(j, g):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(g), XLA_PYTHON_CLIENT_PREALLOCATE="false", CURATION_LIBRARY=j.get("lib", LIB), OPENDUCK_ROOT=R)
    d = f"{R}/runs/{j['name']}"; cks = {int(x.rsplit("_", 1)[1]): x for x in os.listdir(d) if x[:4].isdigit() and not x.endswith(".onnx")}
    for u in UNITS:
        s = u * UNIT; out = f"{OUT}/{j['name']}_{s}.json"
        if os.path.exists(out) or s not in cks: continue
        x = subprocess.run([PY, C + "/curation/eval/eval_clips.py", "--ckpt", f"{d}/{cks[s]}", "--clips", j.get("lib", LIB) + "/eval.json", "--rollouts", "10", "--out", out + ".tmp"], cwd=PG, env=env, capture_output=True, text=True)
        if x.returncode == 0: os.replace(out + ".tmp", out); log(f"eval {j['name']} {s}")
        else: log(f"EVAL FAILED {j['name']} {s}: {x.stderr[-300:]}")
def worker(g, hold):
    while hold():  # wait for the X1 driver to leave the GPU
        time.sleep(60)
    while True:
        j = next_job()
        if j is None: time.sleep(120); 
        else:
            log(f"next {j['name']} on GPU {g}")
            if train(j, g): score(j, g)
        if j is None and all(finished(x["name"]) and scored(x["name"]) for x in jobs()): log(f"worker {g} idle: all jobs done"); return
if __name__ == "__main__":
    x1_done = lambda: "X1 DONE" in open(R + "/x1.out").read()
    ts = [threading.Thread(target=worker, args=(1, lambda: False)), threading.Thread(target=worker, args=(2, lambda: False))]
    log("night queue started"); [t.start() for t in ts]; [t.join() for t in ts]
