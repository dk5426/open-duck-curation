"""Phase 1 lists for one seed from its parent's scores: usage x2_lists_seed.py <seed>."""
import os
import json, random, sys, numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); LIB=R+"open-duck-curation/data/clips_x1b2/"; sd=int(sys.argv[1])
man={c["id"]:c for c in json.load(open(LIB+"manifest.json"))["clips"]}; ids=json.load(open(LIB+"V.json")); good=set(json.load(open(LIB+"A.json")))
L=lambda k: json.load(open(R+f"diag/x2/V_{k}.json"))["clips"]; e=lambda d: np.array([d[i]["score"] for i in ids]); ty=np.array([man[i]["category"] for i in ids])
def rk(x):
    o=np.argsort(x,kind="stable"); r=np.empty(len(x)); r[o]=np.arange(len(x)); return r
def within(s):
    o=np.empty(len(s))
    for t in set(ty): m=ty==t; o[m]=(rk(s[m])+.5)/m.sum()
    return o
top=lambda s,n=84: [ids[j] for j in np.argsort(s,kind="stable")[:n]]
p,z=e(L(f"s{sd}_14417920")),e(L("zero")); w=within(p)
out={"everything":ids,"perfect":[i for i in ids if i in good],"random":random.Random(sd).sample(ids,84),"raw_policy":top(p),"within_policy":top(w),"within_zero":top(within(z)),"within_policy_50":top(w,len(ids)//2)}
for n,v in out.items():
    json.dump(v,open(R+f"diag/x2/s{sd}_list_{n}.json","w")); print(n,len(v),"good",sum(i in good for i in v),"missing types",sorted(set(ty)-{man[i]["category"] for i in v}))
