"""X2 step 1: score every training clip of b2 V (GPU 1) and b2 D (GPU 2) with early checkpoints and with a zero action. Trains nothing."""
import os, subprocess, threading, datetime
R=os.environ["OPENDUCK_ROOT"]; C=R+"/open-duck-curation"; PG=R+"/Open_Duck_Playground"; PY=PG+"/.venv/bin/python"; U=3604480; OUT=R+"/diag/x2"
LIB=C+"/data/clips_x1b2"; lock=threading.Lock()
def log(s):
    with lock: open(R+"/diag/x2_score.out","a").write(f"{datetime.datetime.now():%m-%d %H:%M:%S} {s}\n")
def worker(g,v):
    d=f"{R}/runs/x1b2_{v}_s0"; cks={int(x.rsplit("_",1)[1]):x for x in os.listdir(d) if x[:4].isdigit() and not x.endswith(".onnx")}
    e=dict(os.environ,CUDA_VISIBLE_DEVICES=str(g),XLA_PYTHON_CLIENT_PREALLOCATE="false",CURATION_LIBRARY=LIB,OPENDUCK_ROOT=R)
    for u in (4,1,2,3,6,8,0):
        out=f"{OUT}/{v}_{'zero' if u==0 else u*U}.json"
        if os.path.exists(out): continue
        ck=f"{d}/{cks[u*U if u else 4*U]}"; s=R+"/diag/x2_zero.py" if u==0 else C+"/curation/eval/eval_clips.py"
        x=subprocess.run([PY,s,"--ckpt",ck,"--clips",f"{LIB}/{v}.json","--rollouts","10","--out",out+".tmp"],cwd=PG,env=e,capture_output=True,text=True)
        if x.returncode==0: os.replace(out+".tmp",out); log(f"scored {v} {u}")
        else: log(f"FAILED {v} {u}: {x.stderr[-500:]}")
ts=[threading.Thread(target=worker,args=(1,"V")),threading.Thread(target=worker,args=(2,"D"))]
[t.start() for t in ts]; [t.join() for t in ts]; log("X2 SCORES DONE")
