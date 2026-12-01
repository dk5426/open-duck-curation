"""Equal practice for every V/D run (b1 = clips_x1, b2, b4) with the measured step share of the good clips, against A at equal good steps."""
import os
import json,glob,re
import numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); T=json.load(open(R+"diag/x1b_table.json"))
A={k:v for k,v in T.items() if k.startswith("x1_A_s")}
def share(fn): 
    return sorted((int(re.search(r"_(\d+)\.json",f)[1]),json.load(open(f))["good"]["step_share"]) for f in glob.glob(R+f"open-duck-curation/results/x1/{fn}"))
ARMS=[("x1_V",f"x1_V",f"share_V_*.json",("x1_V_s0","x1_V_s1")),("x1_D","x1_D","share_D_*.json",("x1_D_s0","x1_D_s1"))]
for l in ("b2","b4"):
    for v in "VD": ARMS.append((f"x1{l}_{v}",f"x1{l}_{v}",f"share_{l}_{v}_*.json",(f"x1{l}_{v}_s0",)))
res={}
for nm,_,fn,runs in ARMS:
    sh=share(fn)
    if not sh: print(nm,"no shares"); continue
    print(nm,"good share of steps:",[(round(s/1e6,1),round(x,3)) for s,x in sh])
    g=np.linspace(0,202e6,4001); s=np.interp(np.log(np.maximum(g,1e5)),np.log([x[0] for x in sh]),[x[1] for x in sh])
    cum=np.concatenate([[0],np.cumsum((s[1:]+s[:-1])/2*np.diff(g))])
    for run in runs:
        if run not in T: continue
        print(run,"total M | good M | skill | A s0, A s1 at that many steps")
        for k in sorted(map(int,T[run])):
            G=float(np.interp(k,g,cum)); v=T[run][str(k)]; a=[]
            for r,t in sorted(A.items()):
                ks=np.array(sorted(map(int,t)))
                a.append(float(np.interp(np.log(G),np.log(ks),[t[str(x)]["mean_skill"] for x in ks])) if ks[0]<=G<=ks[-1] else float("nan"))
            res.setdefault(run,[]).append((k,G,v["mean_skill"],a))
            print(f"{k/1e6:7.1f} {G/1e6:7.1f}  {v['mean_skill']:.3f}  {' '.join(f'{x:.3f}' for x in a)}")
json.dump(res,open(R+"diag/x1b_equal.json","w"))
