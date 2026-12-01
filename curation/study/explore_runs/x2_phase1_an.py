"""Phase 1 analysis: every seed and arm, summary JSON + table. Seed 0 = the development run (diag/x2/pilot), seeds 1-3 = the test (diag/x2/pilot_s<seed>). CPU only."""
import os
import sys, os, json, glob, re, numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); sys.path.insert(0,R+"diag"); import x1_stats as X
st=X.still_travel(); es=X.e_still()[0]; U=3604480; W=("side_step","turn_in_place","walk_back","walk_fwd","walk_turn")
ARMS=["everything","perfect","random","raw_policy","within_policy","within_zero","within_policy_50"]
def summ(f):
    c=json.load(open(f))["clips"]; sk=X.skills(c,st,es); s=X.summary(sk,st,c); by={t:float(np.mean([sk[i] for i in sk if st[i]["type"]==t])) for t in sorted({v["type"] for v in st.values()})}
    return dict(skill=s["mean_skill"],cov50=s["cov50"],worst_type=s["worst_type"],worst50=s["worst50"],walk=float(np.mean([by[t] for t in W])),by_type=by,falls=100*sum(x["falls"] for x in c.values())/sum(x["rollouts"] for x in c.values()))
def cross(m,key,y):
    k=sorted(m)
    for a,b in zip(k,k[1:]):
        if m[a][key]<y<=m[b][key]: return (a+(y-m[a][key])/(m[b][key]-m[a][key])*(b-a))/1e6
    return None
out={"seeds":{}}
for sd in (0,1,2,3):
    D=R+("diag/x2/pilot" if sd==0 else f"diag/x2/pilot_s{sd}"); G={}
    for a in ARMS:
        fs=[f for f in glob.glob(f"{D}/{a}_*.json") if re.search(rf"/{a}_(\d+)\.json$",f)]
        if fs: G[a]={int(re.search(r"_(\d+)\.json$",f)[1]):summ(f) for f in fs}
    if not G: continue
    last=max(max(m) for m in G.values()); row={}
    for a,m in G.items():
        row[a]=dict(points=len(m),last=max(m),skill={str(k):m[k]["skill"] for k in m},cov={str(k):m[k]["cov50"] for k in m},walk={str(k):m[k]["walk"] for k in m},by_type={str(k):m[k]["by_type"] for k in m},steps09=cross(m,"cov50",.9),steps07=cross(m,"skill",.7),maxfall=max(v["falls"] for v in m.values()),head_last=m[max(m)]["by_type"]["head"],headbang_last=m[max(m)]["by_type"]["headbang"],worst=(m[max(m)]["worst_type"],m[max(m)]["worst50"]))
    out["seeds"][str(sd)]=row
json.dump(out,open(R+"diag/x2_phase1_an.json","w"))
man={c["id"]:c for c in json.load(open(R+"open-duck-curation/data/clips_x1b2/manifest.json"))["clips"]}; A=set(json.load(open(R+"open-duck-curation/data/clips_x1b2/A.json")))
for sd in (1,2,3):
    for a in ("random","raw_policy","within_policy","within_zero","within_policy_50"):
        f=R+f"diag/x2/s{sd}_list_{a}.json"
        if os.path.exists(f): L=json.load(open(f)); print(f"list s{sd} {a}: {len(L)} clips, {sum(i in A for i in L)} feasible, head feasible {sum(i in A and man[i]['category']=='head' for i in L)}")
for a in ARMS:
    print(f"{a:18s}",end="")
    for sd in (0,1,2,3):
        r=out["seeds"].get(str(sd),{}).get(a)
        print(f" | s{sd} "+(f"{r['skill'].get('64880640',float('nan')):.3f} w{r['walk'].get('64880640',float('nan')):.2f} "+(f"{r['steps09']:.1f}M" if r['steps09'] else ">64.9M" if r['last']>=64880640 else "...") if r else "-"),end="")
    print()
print("means over seeds 1-3 at 64.9M:")
for a in ARMS:
    v=[out["seeds"][str(s)][a]["skill"]["64880640"] for s in (1,2,3) if str(s) in out["seeds"] and a in out["seeds"][str(s)] and "64880640" in out["seeds"][str(s)][a]["skill"]]
    if v: print(f"  {a:18s} n={len(v)} skill {np.mean(v):.3f} (min {min(v):.3f} max {max(v):.3f})")
print("wrote x2_phase1_an.json")
