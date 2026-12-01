"""All X1 / X1b runs: coverage statistics per checkpoint (same formulas as x1_stats.py). Writes diag/x1b_table.json."""
import os
import json,glob,os,re,sys
import numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); sys.path.insert(0,R+"diag"); import x1_stats as X
st=X.still_travel(); es=X.e_still()[0]; rows={}
for f in sorted(glob.glob(R+"diag/x1_early/[AVD]_*.json"))+sorted(glob.glob(R+"diag/x1_night/x1*.json")):
    b=os.path.basename(f); m=re.match(r"(?:([AVD])|(x1\w+?_s\d))_(\d+)\.json$",b)
    if not m: continue
    r=f"x1_{m[1]}_s0" if m[1] else m[2]
    c=json.load(open(f))["clips"]; sk=X.skills(c,st,es); s=X.summary(sk,st,c)
    s["falls"]=100*sum(x["falls"] for x in c.values())/sum(x["rollouts"] for x in c.values()); s["n"]=len(c)
    s["mean_by_type"]={t:float(np.mean([sk[i] for i in sk if st[i]["type"]==t])) for t in s["by_type50"]}
    rows.setdefault(r,{})[int(m[3])]=s
json.dump(rows,open(R+"diag/x1b_table.json","w"))
if __name__=="__main__":
    ks=sorted({k for v in rows.values() for k in v}); print("run".ljust(14),*[f"{k/1e6:6.1f}" for k in ks])
    for key,f in (("mean_skill","%6.3f"),("cov50","%6.2f"),("mean_e","%6.3f"),("falls","%6.1f")):
        print("--",key)
        for r,v in rows.items(): print(r.ljust(14),*[(f%v[k][key]) if k in v else "     -" for k in ks])
