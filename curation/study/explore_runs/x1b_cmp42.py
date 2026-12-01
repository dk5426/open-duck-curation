import os
import sys; sys.path.insert(0,(os.environ["OPENDUCK_ROOT"]+"/diag"))
import x1b_compare as C, json
cps=[3604480,7208960,14417920,21626880,28835840,43253760,64880640,97320960]
print(sorted(C.T))
for a,b in [("x1_V42_s0","x1_A42_s0"),("x1_W42_s0","x1_A42_s0"),("x1_A_s0","x1_A42_s0"),("x1_W42_s0","x1_A_s0"),("x1_V42_s0","x1_W42_s0")]:
    print(a,"minus",b)
    for k in cps:
        x,y=C.load(a,k),C.load(b,k)
        if x is None or y is None: continue
        m,ci,pi,tw=C.cmp(x[0],y[0]); print(f"  {k/1e6:6.1f}M {C.T[a][str(k)]['mean_skill']:.3f} vs {C.T[b][str(k)]['mean_skill']:.3f} diff {m:+.3f} P {pi:.2f} types {tw}/14")
