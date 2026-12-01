"""Equal practice with the measured step shares: V / D at their scored checkpoints against A at the same number of steps on good clips."""
import os
import json,glob,re,sys
import numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); T=json.load(open(R+"diag/x1b_table.json"))
A={k:v for k,v in T.items() if k.startswith("x1_A_s")}
out={}
for arm in "VD":
    sh=sorted((int(re.search(r"_(\d+)\.json",f)[1]),json.load(open(f))["good"]["step_share"]) for f in glob.glob(R+f"open-duck-curation/results/x1/share_{arm}_*.json"))
    print(arm,"good share of steps:",[(round(s/1e6,1),round(x,3)) for s,x in sh])
    g=np.linspace(0,202e6,4001); s=np.interp(np.log(np.maximum(g,1e5)),np.log([x[0] for x in sh]),[x[1] for x in sh])
    cum=np.concatenate([[0],np.cumsum((s[1:]+s[:-1])/2*np.diff(g))])
    for run in (f"x1_{arm}_s0",f"x1_{arm}_s1"):
        if run not in T: continue
        print(run,"total M | good M | skill | A s0 , A s1 at that many steps (interpolated) | e, A e")
        for k in sorted(map(int,T[run])):
            G=float(np.interp(k,g,cum)); v=T[run][str(k)]; a=[];ae=[]
            for r,t in A.items():
                ks=np.array(sorted(map(int,t)));
                if G<ks[0] or G>ks[-1]: a.append(np.nan); ae.append(np.nan); continue
                f=lambda key: float(np.interp(np.log(G),np.log(ks),[t[str(x)][key] for x in ks])); a.append(f("mean_skill")); ae.append(f("mean_e"))
            print(f"{k/1e6:7.1f} {G/1e6:7.1f}  {v['mean_skill']:.3f}  {' '.join(f'{x:.3f}' for x in a)}  e {v['mean_e']:.3f}  {' '.join(f'{x:.3f}' for x in ae)}")
            out.setdefault(run,{})[k]=dict(good=G,skill=v["mean_skill"],A=a)
json.dump(out,open(R+"diag/x1_equal.json","w"))
