"""X2 pilot: mean skill, 0.9 coverage and per-type skill per arm at total steps; references b2 V and A from scratch (x1b_table)."""
import os
import sys, os, json, glob, numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); sys.path.insert(0,R+"diag"); import x1_stats as X
U=3604480; st=X.still_travel(); es=X.e_still()[0]; ids=sorted(st); T=json.load(open(R+"diag/x1b_table.json"))
ARMS=["everything","perfect","within_policy","within_zero","raw_policy","random"]; G={}
def summ(f):
    c=json.load(open(f))["clips"]; sk=X.skills(c,st,es); s=X.summary(sk,st,c); s["by_type"]={t:float(np.mean([sk[i] for i in sk if st[i]["type"]==t])) for t in sorted({v["type"] for v in st.values()})}; s["falls"]=100*sum(x["falls"] for x in c.values())/sum(x["rollouts"] for x in c.values()); return s
for a in ARMS:
    for f in glob.glob(R+f"diag/x2/pilot/{a}_*.json"): k=int(f.rsplit("_",1)[1][:-5]); G.setdefault(a,{})[k]=summ(f)
cps=sorted({k for a in G for k in G[a]})
print("total M:            ",*[f"{k/1e6:6.1f}" for k in cps])
for lab,key in (("skill","mean_skill"),("cov50","cov50"),("falls%","falls")):
    print(lab)
    for a in ARMS:
        if a in G: print(f"  {a:16s}",*[f"{G[a][k][key]:6.3f}" if k in G[a] else "     -" for k in cps])
    for r in ("x1b2_V_s0","x1_A_s0","x1_A_s1"):
        print(f"  ref {r:13s}",*[f"{T[r][str(k)][key]:6.3f}" if str(k) in T[r] else "     -" for k in cps])
def cross(m,y):
    k=sorted(m); v=[m[x]["cov50"] for x in k]
    for i in range(1,len(k)):
        if v[i-1]<y<=v[i]: return (k[i-1]+(y-v[i-1])/(v[i]-v[i-1])*(k[i]-k[i-1]))/1e6
    return float("nan")
print("steps to 0.9 coverage (from 0, M):",{a:round(cross(G[a],.9),1) for a in G}, {r:round(cross({int(k):v for k,v in T[r].items()},.9),1) for r in ("x1b2_V_s0","x1_A_s0","x1_A_s1")})
last=[k for k in cps if all(k in G[a] for a in G)]
if last:
    k=last[-1]; print("per type skill at",k/1e6,"M:"); print(" "*14,*[a[:12].rjust(13) for a in G])
    for t in sorted(list(G.values())[0][k]["by_type"]): print(f"  {t:14s}",*[f"{G[a][k]['by_type'][t]:13.2f}" for a in G])
json.dump({a:{str(k):{x:y for x,y in v.items() if x!="curve"} for k,v in m.items()} for a,m in G.items()},open(R+"diag/x2_pilot_an.json","w"))
