"""Ratio study lists. usage: x2_ratio_lists.py base  -> the training lists of the subsets; x2_ratio_lists.py <n> <lib> -> the five arms' lists from the parent's scores."""
import os
import json, sys, random, numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); LIB={"b2":R+"open-duck-curation/data/clips_x1b2/","b4":R+"open-duck-curation/data/clips_x1b4/"}
def rk(x):
    o=np.argsort(x,kind="stable"); r=np.empty(len(x)); r[o]=np.arange(len(x)); return r
if sys.argv[1]=="base":
    L=LIB["b2"]; man={c["id"]:c for c in json.load(open(L+"manifest.json"))["clips"]}; V=json.load(open(L+"V.json")); A=json.load(open(L+"A.json"))
    inf=[i for i in V if i not in set(A)]; cells={}
    for i in inf: cells.setdefault((man[i]["kind"],man[i]["level"]),[]).append(i)
    for n in (84,162):
        rng=random.Random(0); per={k:n//len(cells) for k in cells}; extra=n-sum(per.values()); order=sorted(cells); rng.shuffle(order)
        for k in order[:extra]: per[k]+=1
        pick=[]
        for k in sorted(cells): pick+=rng.sample(sorted(cells[k]),per[k])
        assert len(pick)==n and len(set(pick))==n
        ids=A+sorted(pick); json.dump(ids,open(R+f"diag/x2/r{n}_train.json","w")); print(n,len(ids),"cells used",sum(v>0 for v in per.values()),"min/max per cell",min(per.values()),max(per.values()))
    json.dump(json.load(open(LIB["b4"]+"V.json")),open(R+"diag/x2/r632_train.json","w"))
else:
    n,key=sys.argv[1],sys.argv[2]; L=LIB[key]; man={c["id"]:c for c in json.load(open(L+"manifest.json"))["clips"]}; A=set(json.load(open(L+"A.json"))); ids=json.load(open(R+f"diag/x2/r{n}_train.json"))
    D=lambda f: {i:c["score"] for i,c in json.load(open(R+f))["clips"].items()}
    p=D(f"diag/x2/V_r{n}_14417920.json"); z=D("diag/x2/V_zero.json" if key=="b2" else "diag/x2/V_b4_zero.json")
    ty=np.array([man[i]["category"] for i in ids]); e=np.array([p[i] for i in ids]); ez=np.array([z[i] for i in ids])
    def within(s):
        o=np.empty(len(s))
        for t in set(ty): m=ty==t; o[m]=(rk(s[m])+.5)/m.sum()
        return o
    top=lambda s: [ids[j] for j in np.argsort(s,kind="stable")[:84]]
    out={"everything":ids,"perfect":[i for i in ids if i in A],"within_policy":top(within(e)),"within_zero":top(within(ez)),"raw_policy":top(e)}
    for k,v in out.items(): json.dump(v,open(R+f"diag/x2/r{n}_list_{k}.json","w")); print(n,k,len(v),"feasible",sum(i in A for i in v),"missing types",sorted(set(ty)-{man[i]["category"] for i in v}))
