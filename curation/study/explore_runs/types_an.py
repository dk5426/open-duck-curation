import os
import json, numpy as np
R=(os.environ["OPENDUCK_ROOT"]+"/"); LIB=R+"open-duck-curation/data/clips_x1b2/"
L=np.load(LIB+"library.npz"); man={c["id"]:c for c in json.load(open(LIB+"manifest.json"))["clips"]}; good=set(json.load(open(LIB+"A.json")))
Q,BP,BQ,LV,AV,CT=[L[k] for k in ("q","base_pos","base_quat","lin_vel","ang_vel","contacts")]
def desc(c, inv):
    i,n=c["index"],c["length"]; q=Q[i,:n]; sd=q.std(0); v=np.abs(np.diff(q,axis=0)).mean(0)*50
    wy=BQ[i,:n]; yaw=np.unwrap(np.arctan2(2*(wy[:,0]*wy[:,3]+wy[:,1]*wy[:,2]),1-2*(wy[:,2]**2+wy[:,3]**2)))
    fwd=np.cos(yaw)*LV[i,:n,0]+np.sin(yaw)*LV[i,:n,1]; lat=-np.sin(yaw)*LV[i,:n,0]+np.cos(yaw)*LV[i,:n,1]
    ct=CT[i,:n]; both=(ct.sum(1)==2).mean(); 
    if inv:  # which joints move (share), direction of travel (sign and share), contact pattern; no absolute amplitude or speed
        s=sd/(sd.sum()+1e-9); d=np.array([np.mean(fwd),np.mean(lat),np.mean(np.diff(yaw))*50]); m=np.abs(d).sum()+1e-9
        return np.concatenate([s, (d/m)*0.7 if np.abs(fwd).mean()+np.abs(lat).mean()>0.01 or abs(d[2])>0.1 else np.zeros(3), [both, ct.mean()]])
    d=[np.abs(fwd).mean(),np.abs(lat).mean(),abs(yaw[-1]-yaw[0])/n*50,fwd.mean(),both,BP[i,:n,2].std()]
    return np.concatenate([sd,v,d])
def rk(x):
    o=np.argsort(x,kind="stable"); r=np.empty(len(x)); r[o]=np.arange(len(x)); return r
def auc(s,bad): r=rk(s)+1; n1=bad.sum(); n0=(~bad).sum(); return (r[bad].sum()-n1*(n1+1)/2)/(n0*n1)
for v in "VD":
    ids=json.load(open(LIB+v+".json")); bad=np.array([i not in good for i in ids]); e=np.array([json.load(open(R+f"diag/x2/{v}_14417920.json"))["clips"][i]["score"] for i in ids]) if False else None
    d=json.load(open(R+f"diag/x2/{v}_14417920.json"))["clips"]; e=np.array([d[i]["score"] for i in ids]); ty=np.array([man[i]["category"] for i in ids])
    def rep(name,s):
        o=np.argsort(s,kind="stable"); k=np.zeros(len(s),bool); k[o[:84]]=True
        gt=sorted(set(ty[~bad])); lost=sum(1 for t in gt if not (k&~bad&(ty==t)).any())
        print(f"{v} {name:34s} AUC {auc(s,bad):.3f} kept {int((k&~bad).sum()):3d}/84 types lost {lost}")
    rep("raw error",e)
    def within(g):
        o=np.empty(len(e))
        for t in set(g): m=g==t; o[m]=(rk(e[m])+.5)/m.sum()
        return o
    rep("within labelled type",within(ty))
    for inv in (0,1):
        X=np.array([desc(man[i],inv) for i in ids]); X=(X-X.mean(0))/(X.std(0)+1e-6)
        D2=((X[:,None]-X[None])**2).sum(-1)
        for kn in (10,20,40):
            s=np.array([np.mean(e[np.argsort(D2[j])[1:kn+1]]<e[j]) for j in range(len(e))]); rep(f"kNN rank k={kn} {'invariant' if inv else 'full'} descr.",s)
        from numpy.random import default_rng
        for K in (8,14,20):  # plain k-means
            rng=default_rng(0); cen=X[rng.choice(len(X),K,replace=False)]
            for _ in range(60):
                a=((X[:,None]-cen[None])**2).sum(-1).argmin(1); cen=np.array([X[a==k].mean(0) if (a==k).any() else cen[k] for k in range(K)])
            rep(f"within k-means K={K} {'invariant' if inv else 'full'}",within(a))
    print()
