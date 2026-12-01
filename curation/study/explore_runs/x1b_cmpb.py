import os
import sys; sys.path.insert(0,(os.environ["OPENDUCK_ROOT"]+"/diag"))
import x1b_compare as C
cps=[3604480,7208960,10813440,14417920,21626880,28835840,32440320,43253760,57671680,64880640,86507520,97320960]
runs=[r for r in sorted(C.T)]; print(runs)
print("run          "+" ".join(f"{k/1e6:6.1f}" for k in cps))
for key in ("mean_skill","cov50","worst50","falls"):
    print(key)
    for r in runs: print(f"{r:12s} "+" ".join((f"{C.T[r][str(k)][key]:6.3f}" if str(k) in C.T[r] else "     -") for k in cps))
for a,b in [("x1b2_V_s0","x1_A_s0"),("x1b2_V_s0","x1_A_s1"),("x1b2_V_s0","x1_V_s0"),("x1b2_D_s0","x1_A_s0"),("x1b2_D_s0","x1_D_s0"),("x1b2_D_s0","x1b2_V_s0")]:
    print(a,"minus",b," ".join(f"{C.T[a][str(k)]['mean_skill']-C.T[b][str(k)]['mean_skill']:+.3f}" if str(k) in C.T[a] and str(k) in C.T[b] else "-" for k in cps))
