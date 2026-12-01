"""X2 step 1 analysis (written before any score was read)."""
import os
import json, os, numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); LIB=R+"open-duck-curation/data/clips_x1b2/"; U=3604480
man={c["id"]:c for c in json.load(open(LIB+"manifest.json"))["clips"]}; good=set(json.load(open(LIB+"A.json")))
CK=[1,2,3,4,6,8]; PREV={2:1,3:1,4:2,6:3,8:4}
def rankdata(x):
    o=np.argsort(x,kind="stable"); r=np.empty(len(x)); xs=x[o]; i=0
    while i<len(x):
        j=i
        while j+1<len(x) and xs[j+1]==xs[i]: j+=1
        r[o[i:j+1]]=(i+j)/2; i=j+1
    return r
def auc(s,bad):
    if bad.all() or not bad.any(): return float("nan")
    r=rankdata(s)+1; n1=bad.sum(); n0=(~bad).sum(); return (r[bad].sum()-n1*(n1+1)/2)/(n0*n1)
def load(v,k):
    f=R+f"diag/x2/{v}_{k}.json"; return json.load(open(f))["clips"] if os.path.exists(f) else None
res={}
for v in "VD":
    ids=json.load(open(LIB+v+".json")); bad=np.array([i not in good for i in ids]); ty=np.array([man[i]["category"] for i in ids]); lev=np.array([man[i].get("level",0) if i not in good else 0 for i in ids])
    gt=sorted(set(ty[~bad])); ng=int((~bad).sum())
    D={k:load(v,k*U) for k in CK}; D["zero"]=load(v,"zero")
    E={k:(np.array([d[i]["score"] for i in ids]) if d else None) for k,d in D.items()}; E2={k:(np.array([d[i]["score_v2"] for i in ids]) if d else None) for k,d in D.items()}
    def within(e):
        o=np.empty(len(e))
        for t in set(ty): m=ty==t; o[m]=(rankdata(e[m])+.5)/m.sum()
        return o
    S={}
    for k in CK+["zero"]:
        if E[k] is None: continue
        S[("raw",k)]=E[k]; S[("v2",k)]=E2[k]
        if v=="V": S[("within",k)]=within(E[k])
        if k in PREV and E[PREV[k]] is not None: S[("progress",k)]=E[k]/np.maximum(E[PREV[k]],1e-3)
    print(f"\n== {v}: {len(ids)} clips, {ng} good. chance: good kept {ng*ng/len(ids):.0f} of {ng}, thrown at 50% = 50%")
    print(f"{'score':10s}{'ckpt':>7s} {'AUC':>6s} {'typeAUC':>8s} {'kept/84':>8s} {'types lost':>11s} {'thrown@50%':>11s}   AUC by level / pair win")
    for (n,k),s in sorted(S.items(),key=lambda x:(x[0][0],99 if x[0][1]=="zero" else x[0][1])):
        o=np.argsort(s,kind="stable"); keep=np.zeros(len(s),bool); keep[o[:ng]]=True; half=np.zeros(len(s),bool); half[o[:len(s)//2]]=True
        ta=np.nanmean([auc(s[ty==t],bad[ty==t]) for t in gt]) if v=="V" else float("nan")
        lost=[t for t in gt if not (keep&~bad&(ty==t)).any()]
        lv=" ".join(f"{l}:{auc(s[~bad|(lev==l)],bad[~bad|(lev==l)]):.2f}" for l in sorted(set(lev[bad])))
        pw=""
        if v=="V":
            ix={i:j for j,i in enumerate(ids)}; w=[s[j]>s[ix[man[i]["derived_from"]]] for j,i in enumerate(ids) if bad[j]]; pw=f" pair {np.mean(w):.2f}"
        kk="zero" if k=="zero" else f"{k*U/1e6:.1f}M"
        print(f"{n:10s}{kk:>7s} {auc(s,bad):6.3f} {ta:8.3f} {int((keep&~bad).sum()):8d} {len(lost):11d} {100*(~half&~bad).sum()/ng:10.0f}%   {lv}{pw}")
        res[f"{v}|{n}|{kk}"]=dict(auc=float(auc(s,bad)),kept=int((keep&~bad).sum()),lost=lost,thrown50=float((~half&~bad).sum()/ng),kept_by_type={t:int((keep&~bad&(ty==t)).sum()) for t in gt})
    for k in (4,8,"zero"):
        if E[k] is None: continue
        print(f"{v} median e by type at {k}: good | bad:",{t:(round(float(np.median(E[k][(ty==t)&~bad])),2),round(float(np.median(E[k][(ty==t)&bad])),2) if ((ty==t)&bad).any() else None) for t in gt})
json.dump(res,open(R+"diag/x2_an.json","w"))
