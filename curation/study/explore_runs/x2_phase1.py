"""Phase 1: after the running seed-1 queue ends, train parents of seeds 2 and 3, score their clips, then 17 arms (seed 1: 3 added, seeds 2 and 3: 7). GPUs 1 and 2."""
import os
import json, os, subprocess, threading, time, datetime, glob
R=os.environ["OPENDUCK_ROOT"]; C=R+"/open-duck-curation"; PG=R+"/Open_Duck_Playground"; LIB=C+"/data/clips_x1b2"; PY=PG+"/.venv/bin/python"
U=3604480; P=4; STEPS=14*U; NE=15; UNITS=[0,1,2,3,4,6,8,10,12,14]; ALL=["everything","perfect","random","raw_policy","within_policy","within_zero","within_policy_50"]
V4={"fixes.reset_angvel_body":True,"fixes.vel_at_base":True,"fixes.resample_on_reset":True,"fixes.reset_in_range":True}
lock=threading.Lock()
def log(s):
    with lock: open(R+"/x2_phase1.out","a").write(datetime.datetime.now().strftime("%m-%d %H:%M:%S ")+s+"\n")
OUT=lambda sd: R+f"/diag/x2/pilot_s{sd}"; parent=lambda sd: f"x2s{sd}_parent"
def finished(n):
    f=f"{R}/runs/{n}/launch.txt"; return os.path.exists(f) and "exit rc=0" in open(f).read()
def base_env(sd,clips,ne): return dict(os.environ,OPENDUCK_ROOT=R,CURATION_LIBRARY=LIB,CURATION_CLIPS=clips,TRACKING_OVERRIDES=json.dumps(V4),PPO_OVERRIDES_JSON=json.dumps({"seed":sd,"num_evals":ne}))
def ck_of(run,label): return [f"{R}/runs/{run}/{x}" for x in os.listdir(f"{R}/runs/{run}") if x[:4].isdigit() and not x.endswith(".onnx") and x.endswith(f"_{label}")][0]
def launch(n,g,steps,env,args,logfile):
    for _ in range(60):
        if finished(n): return True
        rc=subprocess.call([R+"/tools/launch_train.sh",str(g),n,str(steps),"--env","tracking"]+args,env=env,cwd=R,stdout=open(logfile,"a"),stderr=subprocess.STDOUT)
        if rc==0 and finished(n): return True
        if rc in (2,3,4): log(f"{n}: GPU {g} busy (rc {rc}), retry in 2 min"); time.sleep(120); continue
        log(f"FAILED {n} rc {rc}"); return False
    return finished(n)
def prepare(sd,g):
    os.makedirs(OUT(sd)+"/launch",exist_ok=True); n=parent(sd); log(f"parent of seed {sd}: training to 14.4M on GPU {g}")
    if not launch(n,g,4*U,base_env(sd,LIB+"/V.json",5),[],OUT(sd)+"/launch/parent.out"): raise RuntimeError("parent")
    json.dump({"learner":"ppo","tracking_overrides":V4,"clip_weights":None},open(f"{R}/runs/{n}/learner.json","w"),indent=1)
    e=dict(os.environ,CUDA_VISIBLE_DEVICES=str(g),XLA_PYTHON_CLIENT_PREALLOCATE="false",CURATION_LIBRARY=LIB,OPENDUCK_ROOT=R)
    x=subprocess.run([PY,C+"/curation/eval/eval_clips.py","--ckpt",ck_of(n,4*U),"--clips",LIB+"/V.json","--rollouts","10","--out",R+f"/diag/x2/V_s{sd}_14417920.json"],cwd=PG,env=e,capture_output=True,text=True)
    if x.returncode: log(f"FAILED parent scoring {sd}: {x.stderr[-300:]}"); raise RuntimeError("scoring")
    y=subprocess.run(["python3",R+"/diag/x2_lists_seed.py",str(sd)],capture_output=True,text=True); log(f"lists seed {sd}: "+(y.stdout.replace(chr(10)," | ") if y.returncode==0 else "FAILED "+y.stderr[-300:]))
    if y.returncode: raise RuntimeError("lists")
def arm(sd,a,g):
    n=f"x2p_{a}_s{sd}"; os.makedirs(OUT(sd)+"/launch",exist_ok=True)
    env=base_env(sd,f"{R}/diag/x2/s{sd}_list_{a}.json",NE)
    if not launch(n,g,STEPS,env,["--restore_checkpoint_path",ck_of(parent(sd),P*U)],OUT(sd)+f"/launch/{n}.out"): return
    json.dump({"learner":"ppo","tracking_overrides":V4,"clip_weights":None},open(f"{R}/runs/{n}/learner.json","w"),indent=1); log(f"trained {n} (GPU {g})")
    d=f"{R}/runs/{n}"; cks={int(x.rsplit("_",1)[1]):x for x in os.listdir(d) if x[:4].isdigit() and not x.endswith(".onnx")}
    e=dict(os.environ,CUDA_VISIBLE_DEVICES=str(g),XLA_PYTHON_CLIENT_PREALLOCATE="false",CURATION_LIBRARY=LIB,OPENDUCK_ROOT=R)
    for u in UNITS:
        if u==0 and a!="everything": continue
        s=u*U; out=f"{OUT(sd)}/{a}_{(P+u)*U}.json"
        if os.path.exists(out) or s not in cks: continue
        x=subprocess.run([PY,C+"/curation/eval/eval_clips.py","--ckpt",f"{d}/{cks[s]}","--clips",LIB+"/eval.json","--rollouts","10","--out",out+".tmp"],cwd=PG,env=e,capture_output=True,text=True)
        if x.returncode==0: os.replace(out+".tmp",out); log(f"eval s{sd} {a} {(P+u)*U}")
        else: log(f"EVAL FAILED s{sd} {a} {(P+u)*U}: {x.stderr[-300:]}")
jobs=[(1,a) for a in ("perfect","random","within_policy_50")]+[(2,a) for a in ALL]+[(3,a) for a in ALL]; todo=list(jobs); started=[]
ok={2:threading.Event(),3:threading.Event()}; bad=[]
def worker(g,sd):
    try: prepare(sd,g); ok[sd].set()
    except Exception as ex: log(f"FAILED preparing seed {sd}: {ex}"); bad.append(sd)
    if sd==2 and os.path.exists(f"{R}/diag/x2/V_s1_14417920.json") and not os.path.exists(f"{R}/diag/x2/s1_list_perfect.json"): subprocess.run(["python3",R+"/diag/x2_lists_seed.py","1"])
    while True:
        with lock:
            i=next((k for k,(s,a) in enumerate(todo) if s==1 or (ok[s].is_set() and s not in bad)),None)
            if i is None and not any(s not in bad and not ok[s].is_set() for s,_ in todo): break
            job=todo.pop(i) if i is not None else None
        if job is None: time.sleep(30); continue
        try: log(f"next s{job[0]} {job[1]} on GPU {g}"); arm(job[0],job[1],g)
        except Exception as ex: log(f"FAILED s{job[0]} {job[1]}: {ex}")
    log(f"worker {g} done")
if __name__=="__main__":
    log("phase 1 queue waiting for the seed-1 queue")
    while subprocess.run(["pgrep","-f","[x]2_pilot_s1.py"],capture_output=True).returncode==0: time.sleep(60)
    log("phase 1 queue started"); ts=[threading.Thread(target=worker,args=(1,2)),threading.Thread(target=worker,args=(2,3))]; [t.start() for t in ts]; [t.join() for t in ts]; log("PHASE 1 DONE")
