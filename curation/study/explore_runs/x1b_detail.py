import os
import sys; sys.path.insert(0,(os.environ["OPENDUCK_ROOT"]+"/diag"))
import x1b_compare as C, numpy as np, json
T=C.T; cps=[3604480,7208960,10813440,14417920,21626880,28835840,32440320,43253760,57671680,64880640,86507520,97320960]
print("seed1-seed0 mean skill at", [round(k/1e6,1) for k in cps])
for a in "AVD": print(a,[round(T[f"x1_{a}_s1"][str(k)]["mean_skill"]-T[f"x1_{a}_s0"][str(k)]["mean_skill"],3) for k in cps])
print("arm gap A-arm, seed pairs 0/1")
for a in "VD":
    for s in (0,1): print(a,s,[round(T[f"x1_A_s{s}"][str(k)]["mean_skill"]-T[f"x1_{a}_s{s}"][str(k)]["mean_skill"],3) for k in cps])
for a in "VD":
    print("all 4 pairings, smallest/largest gap",a,[(round(min(T[f"x1_A_s{s}"][str(k)]["mean_skill"]-T[f"x1_{a}_s{t}"][str(k)]["mean_skill"] for s in(0,1) for t in(0,1)),3),round(max(T[f"x1_A_s{s}"][str(k)]["mean_skill"]-T[f"x1_{a}_s{t}"][str(k)]["mean_skill"] for s in(0,1) for t in(0,1)),3)) for k in cps])
runs=["x1_A_s0","x1_A_s1","x1_V_s0","x1b2_V_s0","x1b4_V_s0","x1_D_s0","x1b2_D_s0","x1b4_D_s0"]
for k in (28835840,97320960):
    print("\nper type skill at",k/1e6); print(" "*14,*[r[2:].replace("_s0","") .rjust(7) for r in runs])
    S={r:C.load(r,k)[0] for r in runs}
    for t in C.types: print(f"{t:14s}",*[f"{S[r][C.P[t]].mean():7.2f}" for r in runs])
E=json.load(open("x1b_equal.json"))
print("\nA-equivalent steps: A needs S total to reach that skill; good G; total K; (S-G)/(K-G)")
def need(y,r):
    ks=sorted(map(int,T[r])); v=[T[r][str(k)]["mean_skill"] for k in ks]
    for i in range(1,len(ks)):
        if v[i]>=y>v[i-1]: return ks[i-1]+(y-v[i-1])/(v[i]-v[i-1])*(ks[i]-ks[i-1])
    return float("nan")
for r in E:
    if r.endswith("s1"): continue
    for k,G,y,_ in E[r]:
        if k in (28835840,64880640,97320960):
            print(r,f"K {k/1e6:.1f} G {G/1e6:.1f} skill {y:.3f}", *[f"A s{s}: S {need(y,f'x1_A_s{s}')/1e6:.1f} w {(need(y,f'x1_A_s{s}')-G)/(k-G):.2f}" for s in (0,1)])
print("max falls % per run:",{r:round(max(T[r][k]["falls"] for k in T[r]),2) for r in T})
