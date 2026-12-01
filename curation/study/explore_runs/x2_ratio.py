"""Ratio study queue (seed 1): after the Phase 1 queue ends, parents for 84, 162 and 632 infeasible clips, then five arms each. GPUs 1 and 2."""
import os
import json, os, subprocess, threading, time, datetime
R=os.environ["OPENDUCK_ROOT"]; C=R+"/open-duck-curation"; PG=R+"/Open_Duck_Playground"; PY=PG+"/.venv/bin/python"; U=3604480; P=4; STEPS=14*U; NE=15; UNITS=[0,1,2,3,4,6,8,10,12,14]
NS=[84,162,632]; KEY={84:"b2",162:"b2",632:"b4"}; LIBS={"b2":C+"/data/clips_x1b2","b4":C+"/data/clips_x1b4"}; ARMS=["everything","perfect","within_policy","within_zero","raw_policy"]
V4={"fixes.reset_angvel_body":True,"fixes.vel_at_base":True,"fixes.resample_on_reset":True,"fixes.reset_in_range":True}
lock=threading.Lock()
def log(s):
    with lock: open(R+"/x2_ratio.out","a").write(datetime.datetime.now().strftime("%m-%d %H:%M:%S ")+s+"\n")
finished=lambda n: os.path.exists(f"{R}/runs/{n}/launch.txt") and "exit rc=0" in open(f"{R}/runs/{n}/launch.txt").read()
def env(n,clips,ne,sd=1): return dict(os.environ,OPENDUCK_ROOT=R,CURATION_LIBRARY=LIBS[KEY[n]],CURATION_CLIPS=clips,TRACKING_OVERRIDES=json.dumps(V4),PPO_OVERRIDES_JSON=json.dumps({"seed":sd,"num_evals":ne}))
def launch(run,g,steps,e,args,logf):
    for _ in range(60):
        if finished(run): return True
        rc=subprocess.call([R+"/tools/launch_train.sh",str(g),run,str(steps),"--env","tracking"]+args,env=e,cwd=R,stdout=open(logf,"a"),stderr=subprocess.STDOUT)
        if rc==0 and finished(run): return True
        if rc in (2,3,4): log(f"{run}: GPU {g} busy (rc {rc}), retry in 2 min"); time.sleep(120); continue
        log(f"FAILED {run} rc {rc}"); return False
    return finished(run)
def ck(run,label): return [f"{R}/runs/{run}/{x}" for x in os.listdir(f"{R}/runs/{run}") if x[:4].isdigit() and not x.endswith(".onnx") and x.endswith(f"_{label}")][0]
def score(clips,out,ckpt,g,n,script=None):
    e=dict(os.environ,CUDA_VISIBLE_DEVICES=str(g),XLA_PYTHON_CLIENT_PREALLOCATE="false",CURATION_LIBRARY=LIBS[KEY[n]],OPENDUCK_ROOT=R)
    x=subprocess.run([PY,script or C+"/curation/eval/eval_clips.py","--ckpt",ckpt,"--clips",clips,"--rollouts","10","--out",out+".tmp"],cwd=PG,env=e,capture_output=True,text=True)
    if x.returncode: log(f"FAILED scoring {out.split('/')[-1]}: {x.stderr[-300:]}"); return False
    os.replace(out+".tmp",out); return True
ok={n:threading.Event() for n in NS}; bad=set(); todo=[("prep",n) for n in NS]+[("arm",n,a) for n in NS for a in ARMS]
def prep(n,g):
    run=f"x2r{n}_parent_s1"; os.makedirs(R+f"/diag/x2/ratio_{n}_s1/launch",exist_ok=True); log(f"parent {n}: training on GPU {g}")
    train=R+f"/diag/x2/r{n}_train.json"
    if not launch(run,g,4*U,env(n,train,5),[],R+f"/diag/x2/ratio_{n}_s1/launch/parent.out"): raise RuntimeError("parent")
    json.dump({"learner":"ppo","tracking_overrides":V4,"clip_weights":None},open(f"{R}/runs/{run}/learner.json","w"),indent=1)
    if not score(train,R+f"/diag/x2/V_r{n}_14417920.json",ck(run,4*U),g,n): raise RuntimeError("scoring")
    if n==632 and not os.path.exists(R+"/diag/x2/V_b4_zero.json") and not score(train,R+"/diag/x2/V_b4_zero.json",ck(run,4*U),g,n,R+"/diag/x2_zero.py"): raise RuntimeError("zero scoring")
    y=subprocess.run(["python3",R+"/diag/x2_ratio_lists.py",str(n),KEY[n]],capture_output=True,text=True); log(f"lists {n}: "+(y.stdout.replace(chr(10)," | ") if y.returncode==0 else "FAILED "+y.stderr[-300:]))
    if y.returncode: raise RuntimeError("lists")
def arm(n,a,g):
    run=f"x2r{n}_{a}_s1"
    if not launch(run,g,STEPS,env(n,R+f"/diag/x2/r{n}_list_{a}.json",NE),["--restore_checkpoint_path",ck(f"x2r{n}_parent_s1",P*U)],R+f"/diag/x2/ratio_{n}_s1/launch/{run}.out"): return
    json.dump({"learner":"ppo","tracking_overrides":V4,"clip_weights":None},open(f"{R}/runs/{run}/learner.json","w"),indent=1); log(f"trained {run}")
    d=f"{R}/runs/{run}"; cks={int(x.rsplit("_",1)[1]):x for x in os.listdir(d) if x[:4].isdigit() and not x.endswith(".onnx")}
    for u in UNITS:
        if (u==0 and a!="everything") or u*U not in cks: continue
        out=R+f"/diag/x2/ratio_{n}_s1/{a}_{(P+u)*U}.json"
        if not os.path.exists(out) and score(LIBS[KEY[n]]+"/eval.json",out,f"{d}/{cks[u*U]}",g,n): log(f"eval r{n} {a} {(P+u)*U}")
def worker(g):
    while True:
        with lock:
            i=next((k for k,j in enumerate(todo) if j[0]=="prep" or ok[j[1]].is_set()),None); job=todo.pop(i) if i is not None else None
            if job is None and not any(j[0]=="arm" and j[1] not in bad for j in todo): break
        if job is None: time.sleep(30); continue
        try:
            if job[0]=="prep": prep(job[1],g); ok[job[1]].set()
            else: log(f"next r{job[1]} {job[2]} on GPU {g}"); arm(job[1],job[2],g)
        except Exception as ex: log(f"FAILED {job}: {ex}"); bad.add(job[1])
    log(f"worker {g} done")
if __name__=="__main__":
    log("ratio queue waiting for Phase 1")
    while subprocess.run(["pgrep","-f","[x]2_phase1.py"],capture_output=True).returncode==0: time.sleep(60)
    if not os.path.exists(R+"/diag/x2/r84_train.json"): subprocess.run(["python3",R+"/diag/x2_ratio_lists.py","base"],check=True)
    log("ratio queue started"); ts=[threading.Thread(target=worker,args=(g,)) for g in (1,2)]; [t.start() for t in ts]; [t.join() for t in ts]; log("RATIO DONE")
