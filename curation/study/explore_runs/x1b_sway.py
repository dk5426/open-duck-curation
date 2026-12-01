import os
import sys; sys.path.insert(0,(os.environ["OPENDUCK_ROOT"]+"/diag"))
import x1b_compare as C, numpy as np
cps=[7208960,10813440,14417920,21626880,28835840,32440320,43253760,57671680,64880640,86507520,97320960]
S={r:{k:C.load(r,k)[0] for k in cps} for r in ("x1_A_s0","x1_A_s1","x1_A42_s0","x1_V42_s0","x1_W42_s0")}
def tb(v,types): return float(np.mean([v[C.P[t]].mean() for t in types]))
ty=[t for t in C.types if t!="sway"]
print("            ",*[f"{k/1e6:6.1f}" for k in cps])
for a,b in (("V42","A42"),("W42","A42"),("A42","A"),("W42","A"),("W42","A1")):
    ra="x1_"+a+"_s0" if a!="A1" else "x1_A_s1"; rb="x1_A_s0" if b=="A" else ("x1_A_s1" if b=="A1" else f"x1_{b}_s0")
    ra="x1_A_s0" if a=="A" else ra
    for nm,tt in (("all",C.types),("no sway",ty)):
        print(f"{a}-{b} {nm:8s}",*[f"{tb(S[ra][k],tt)-tb(S[rb][k],tt):+6.3f}" for k in cps])
