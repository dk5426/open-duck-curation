"""Step shares (curation/analysis/step_share.py) of the b2/b4 runs at 4 checkpoints, on GPUs 1 and 2 after the night queue ended."""
import os, subprocess, threading, datetime, glob
R=os.environ["OPENDUCK_ROOT"]; C=R+"/open-duck-curation"; PG=R+"/Open_Duck_Playground"; PY=PG+"/.venv/bin/python"; U=3604480
OUT=R+"/open-duck-curation/results/x1"; log=open(R+"/diag/x1b_shares.out","a")
jobs=[(v,l) for l in ("b2","b4") for v in ("V","D")]
def one(v,l,g):
    run=f"x1{l}_{v}_s0"; lib=f"{C}/data/clips_x1{l}"
    cks={int(x.rsplit("_",1)[1]):x for x in os.listdir(f"{R}/runs/{run}") if x[:4].isdigit() and not x.endswith(".onnx")}
    for u in (1,3,9,27):
        s=u*U; out=f"{OUT}/share_{l}_{v}_{s}.json"
        if os.path.exists(out) or s not in cks: continue
        e=dict(os.environ,CUDA_VISIBLE_DEVICES=str(g),XLA_PYTHON_CLIENT_PREALLOCATE="false",CURATION_LIBRARY=lib,CURATION_CLIPS=f"{lib}/{v}.json",OPENDUCK_ROOT=R)
        x=subprocess.run([PY,C+"/curation/analysis/step_share.py","--ckpt",f"{R}/runs/{run}/{cks[s]}","--groups",lib+"/groups.json","--out",out],cwd=PG,env=e,capture_output=True,text=True)
        log.write(f"{datetime.datetime.now():%m-%d %H:%M:%S} {run} {s} rc {x.returncode} {x.stderr[-200:] if x.returncode else ''}\n"); log.flush()
def worker(g,js):
    for v,l in js: one(v,l,g)
ts=[threading.Thread(target=worker,args=(1,jobs[::2])),threading.Thread(target=worker,args=(2,jobs[1::2]))]
[t.start() for t in ts]; [t.join() for t in ts]; log.write("SHARES DONE\n"); log.flush()
