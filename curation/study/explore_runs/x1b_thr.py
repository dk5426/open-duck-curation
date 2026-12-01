import os
import json,numpy as np
T=json.load(open((os.environ["OPENDUCK_ROOT"]+"/diag/x1b_table.json")))
def cross(r,key,y):
    ks=sorted(map(int,T[r])); v=[T[r][str(k)][key] for k in ks]
    for i in range(1,len(ks)):
        if v[i-1]<y<=v[i]: return (ks[i-1]+(y-v[i-1])/(v[i]-v[i-1])*(ks[i]-ks[i-1]))/1e6
    return float("nan")
for key,y in (("mean_skill",.5),("mean_skill",.7),("mean_skill",.78),("cov50",.5),("cov50",.9)):
    print(f"steps (M) to {key} {y}:",{r:round(cross(r,key,y),1) for r in T})
