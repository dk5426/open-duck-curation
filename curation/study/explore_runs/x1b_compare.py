"""Paired statistics of X1 / X1b: per checkpoint, (a) type-balanced skill difference with a bootstrap over motions (resampled
within type, so it covers the choice of motions, not the seeds), (b) probability of improvement over motions (type-balanced) and
number of types better, (c) w = worth of an impossible-clip step in good steps (measured step shares, runs of A as the yardstick)."""
import os
import json,glob,os,re,sys
import numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); sys.path.insert(0,R+"diag"); import x1_stats as X
st=X.still_travel(); es=X.e_still()[0]; T=json.load(open(R+"diag/x1b_table.json")); ids=sorted(st); ty=np.array([st[i]["type"] for i in ids]); types=sorted(set(ty))
def load(run,k):
    f=[R+f"diag/x1_early/{run[3]}_{k}.json" if run.endswith("_s0") and len(run)==7 else None, R+f"diag/x1_night/{run}_{k}.json"]
    for x in f:
        if x and os.path.exists(x):
            c=json.load(open(x))["clips"]; return np.array([X.skills(c,st,es)[i] for i in ids]),np.array([c[i]["score"] for i in ids])
    return None
P={t:np.where(ty==t)[0] for t in types}; tb=lambda d: float(np.mean([d[P[t]].mean() for t in types]))
rng=np.random.default_rng(0); D=[(np.concatenate([rng.choice(P[t],len(P[t])) for t in types])) for _ in range(2000)]
def cmp(a,b):
    d=a-b; m=tb(d); bs=[]
    for s in D: bs.append(np.mean([d[s[np.isin(ty[s],[t])]].mean() for t in types]))
    pi=np.mean([np.mean((a[P[t]][:,None]>b[P[t]][None,:])*1.+(a[P[t]][:,None]==b[P[t]][None,:])*.5) for t in types])
    return m,np.percentile(bs,[2.5,97.5]),pi,sum(a[P[t]].mean()>b[P[t]].mean() for t in types)
def ks(r): return sorted(map(int,T[r]))
if __name__=="__main__":
    runs=sorted(T); pairs=[("x1_A_s0","x1_V_s0"),("x1_A_s0","x1_D_s0"),("x1_A_s1","x1_V_s0"),("x1_A_s1","x1_A_s0")]+[(a,b) for a,b in (("x1_A_s1","x1_V_s1"),("x1_A_s1","x1_D_s1")) if b in T]
    cps=[3604480,14417920,21626880,28835840,43253760,64880640,97320960]
    for a,b in pairs:
        print(a,"minus",b)
        for k in cps:
            x,y=load(a,k),load(b,k)
            if x is None or y is None: continue
            m,ci,pi,tw=cmp(x[0],y[0]); print(f"  {k/1e6:6.1f}M  skill diff {m:+.3f} [{ci[0]:+.3f},{ci[1]:+.3f}]  P(a>b) {pi:.2f}  types better {tw}/14")
    # w
    for arm in "VD":
        sh=sorted((int(re.search(r"_(\d+)\.json",f)[1]),json.load(open(f))["good"]["step_share"]) for f in glob.glob(R+f"open-duck-curation/results/x1/share_{arm}_*.json"))
        g=np.linspace(0,202e6,4001); s=np.interp(np.log(np.maximum(g,1e5)),np.log([x[0] for x in sh]),[x[1] for x in sh]); cum=np.concatenate([[0],np.cumsum((s[1:]+s[:-1])/2*np.diff(g))])
        for A in ("x1_A_s0","x1_A_s1"):
            ka=ks(A); sa=np.array([T[A][str(k)]["mean_skill"] for k in ka]); out=[]
            for k in ks(f"x1_{arm}_s0"):
                y=T[f"x1_{arm}_s0"][str(k)]["mean_skill"]; G=float(np.interp(k,g,cum))
                j=np.where(sa>=y)[0]
                if len(j)==0 or j[0]==0: continue
                i=j[0]; S=ka[i-1]+(y-sa[i-1])/(sa[i]-sa[i-1])*(ka[i]-ka[i-1]); out.append(f"{k/1e6:.0f}M w={(S-G)/(k-G):.2f}")
            print(f"w of {arm} impossible steps, yardstick {A}:"," ".join(out[:12]))
