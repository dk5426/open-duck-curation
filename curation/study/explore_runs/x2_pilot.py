"""X2 pilot queue: six arms continued from b2 V seed 0 at 14.4M for 50.46M steps (restart, same settings), scored on the exam. GPUs 1 and 2."""
import os
import json, os, subprocess, threading, time, datetime
R=os.environ["OPENDUCK_ROOT"]; C=R+"/open-duck-curation"; PG=R+"/Open_Duck_Playground"; LIB=C+"/data/clips_x1b2"; PY=PG+"/.venv/bin/python"
OUT=R+"/diag/x2/pilot"; os.makedirs(OUT+"/launch",exist_ok=True); U=3604480; P=4; STEPS=14*U; NE=15; UNITS=[0,1,2,3,4,6,8,10,12,14]
PARENT=[f"{R}/runs/x1b2_V_s0/{x}" for x in os.listdir(R+"/runs/x1b2_V_s0") if x.endswith(f"_{P*U}")][0]
V4={"fixes.reset_angvel_body":True,"fixes.vel_at_base":True,"fixes.resample_on_reset":True,"fixes.reset_in_range":True}
ARMS=["everything","perfect","within_policy","within_zero","raw_policy","random"]
lock=threading.Lock(); todo=list(ARMS)
def log(s):
    with lock: open(R+"/x2_pilot.out","a").write(datetime.datetime.now().strftime("%m-%d %H:%M:%S ")+s+"\n")
def finished(n):
    f=f"{R}/runs/{n}/launch.txt"; return os.path.exists(f) and "exit rc=0" in open(f).read()
def train(arm,g):
    n=f"x2p_{arm}_s0"
    env=dict(os.environ,OPENDUCK_ROOT=R,CURATION_LIBRARY=LIB,CURATION_CLIPS=f"{R}/diag/x2/list_{arm}.json",TRACKING_OVERRIDES=json.dumps(V4),PPO_OVERRIDES_JSON=json.dumps({"seed":0,"num_evals":NE}))
    for _ in range(60):
        if finished(n): break
        rc=subprocess.call([R+"/tools/launch_train.sh",str(g),n,str(STEPS),"--env","tracking","--restore_checkpoint_path",PARENT],env=env,cwd=R,stdout=open(f"{OUT}/launch/{n}.out","a"),stderr=subprocess.STDOUT)
        if rc==0 and finished(n): break
        if rc in (2,3,4): log(f"{n}: GPU {g} busy (rc {rc}), retry in 2 min"); time.sleep(120); continue
        log(f"FAILED {n} rc {rc}"); return False
    json.dump({"learner":"ppo","tracking_overrides":V4,"clip_weights":None},open(f"{R}/runs/{n}/learner.json","w"),indent=1); log(f"trained {n} (GPU {g})"); return True
def score(arm,g):
    n=f"x2p_{arm}_s0"; d=f"{R}/runs/{n}"; cks={int(x.rsplit("_",1)[1]):x for x in os.listdir(d) if x[:4].isdigit() and not x.endswith(".onnx")}
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(g),XLA_PYTHON_CLIENT_PREALLOCATE="false",CURATION_LIBRARY=LIB,OPENDUCK_ROOT=R)
    for u in UNITS:
        if u==0 and arm!="everything": continue   # the restored parent itself, scored once
        s=u*U; out=f"{OUT}/{arm}_{(P+u)*U}.json"
        if os.path.exists(out) or s not in cks: continue
        x=subprocess.run([PY,C+"/curation/eval/eval_clips.py","--ckpt",f"{d}/{cks[s]}","--clips",LIB+"/eval.json","--rollouts","10","--out",out+".tmp"],cwd=PG,env=env,capture_output=True,text=True)
        if x.returncode==0: os.replace(out+".tmp",out); log(f"eval {arm} {(P+u)*U}")
        else: log(f"EVAL FAILED {arm} {(P+u)*U}: {x.stderr[-300:]}")
def worker(g):
    while True:
        with lock:
            if not todo: break
            arm=todo.pop(0)
        log(f"next {arm} on GPU {g}")
        if train(arm,g): score(arm,g)
    log(f"worker {g} done")
if __name__=="__main__":
    log("pilot queue started"); ts=[threading.Thread(target=worker,args=(g,)) for g in (1,2)]; [t.start() for t in ts]; [t.join() for t in ts]; log("PILOT DONE")
