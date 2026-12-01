"""X2 pilot: the six training lists on b2 V from step 1's scores (14.4M checkpoint and zero action). 84 clips each, except everything."""
import os
import json, random, numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); LIB=R+"open-duck-curation/data/clips_x1b2/"
import importlib.util
man={c["id"]:c for c in json.load(open(LIB+"manifest.json"))["clips"]}; ids=json.load(open(LIB+"V.json")); good=set(json.load(open(LIB+"A.json")))
L=lambda k: json.load(open(R+f"diag/x2/V_{k}.json"))["clips"]
e=lambda d: np.array([d[i]["score"] for i in ids])
ty=np.array([man[i]["category"] for i in ids])
def rankdata(x):
    o=np.argsort(x,kind="stable"); r=np.empty(len(x)); r[o]=np.arange(len(x)); return r
def within(s):
    o=np.empty(len(s))
    for t in set(ty): m=ty==t; o[m]=(rankdata(s[m])+.5)/m.sum()
    return o
top=lambda s: [ids[j] for j in np.argsort(s,kind="stable")[:84]]
p,z=e(L("14417920")),e(L("zero"))
out={"everything":ids,"perfect":[i for i in ids if i in good],"within_policy":top(within(p)),"within_zero":top(within(z)),"raw_policy":top(p),"random":random.Random(0).sample(ids,84)}
for n,v in out.items():
    json.dump(v,open(R+f"diag/x2/list_{n}.json","w")); print(n,len(v),"good",sum(i in good for i in v),"types with no clip",sorted(set(ty)-{man[i]["category"] for i in v}))
