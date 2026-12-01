"""Phase 1 figure and LaTeX table rows from x2_phase1_an.json. usage: phase1_report.py <out.pdf> <seeds e.g. 1,2,3>; mean line with the min-max band of the seeds."""
import json, sys, numpy as np, matplotlib; matplotlib.use("pdf"); import matplotlib.pyplot as plt
O=json.load(open("x2_phase1_an.json"))["seeds"]; seeds=sys.argv[2].split(","); T=json.load(open("x1b_table.json"))
plt.rcParams.update({"font.size":8.5,"axes.spines.top":False,"axes.spines.right":False,"font.family":"serif","pdf.fonttype":42,"axes.linewidth":.6,"legend.frameon":False,"legend.fontsize":7})
N=[("perfect","perfect (84 feasible)","#1b9e4b","-"),("within_policy","type-normalised (ours)","#257de0","-"),("within_policy_50","type-norm., keep half","#257de0","--"),("within_zero","type-norm., no policy","#7a5cc6","-"),("everything","everything","#555555","-"),("random","random","#c9a20b","-"),("raw_policy","raw error","#c9560b","-")]
fig,ax=plt.subplots(1,3,figsize=(7.16,2.75),layout="constrained"); C={"A":"#257de0","V":"#c9560b","D":"#6f3fc6"}
for g in "AVD":
    for s,ls in ((0,"-"),(1,"--")):
        k=[v for v in sorted(map(int,T[f"x1_{g}_s{s}"])) if v<=1e8]; ax[0].plot([v/1e6 for v in k],[T[f"x1_{g}_s{s}"][str(v)]["mean_skill"] for v in k],color=C[g],ls=ls,lw=1.1)
ax[0].set_title("(a) X1",loc="left",fontsize=9); ax[0].set_xlim(0,100); ax[0].set_ylim(.15,.86)
for i,key in enumerate(("skill","walk")):
    a=ax[1+i]
    for n,l,c,ls in N:
        ss=[s for s in seeds if s in O and n in O[s]]
        if not ss: continue
        k=sorted(set.intersection(*[set(map(int,O[s][n][key])) for s in ss])); Y=np.array([[O[s][n][key][str(x)] for x in k] for s in ss])
        ev=[O[s]["everything"][key].get("14417920") for s in ss if "everything" in O[s] and "14417920" in O[s]["everything"][key]]
        x=np.array(k)/1e6
        if ev and 14417920 not in k: x=np.r_[14.41792,x]; Y=np.c_[np.array(ev)[:len(Y)] if len(ev)==len(Y) else np.full(len(Y),np.mean(ev)),Y]
        a.plot(x,Y.mean(0),color=c,ls=ls,lw=1.2,label=l); 
        if len(ss)>1: a.fill_between(x,Y.min(0),Y.max(0),color=c,alpha=.13,lw=0)
    a.set_title(("(b) Phase 1, all types","(c) Phase 1, walking types")[i],loc="left",fontsize=9); a.set_xlim(14,66); a.set_ylim(0,.88)
for a in ax: a.set_xlabel("total training steps (millions)"); a.set_ylabel("mean skill"); a.grid(axis="y",color="#eee",lw=.5); a.set_axisbelow(True)
h,l=ax[1].get_legend_handles_labels(); fig.legend(h,l,loc="outside lower right",ncol=2,handlelength=1.4,columnspacing=1.2)
fig.legend([plt.Line2D([],[],color=C[g],lw=1.4) for g in "AVD"],["A (84 feasible)","V (+162 versions)","D (+162 other kinds)"],loc="outside lower left",ncol=1,handlelength=1.4,labelspacing=.2)
fig.savefig(sys.argv[1]); fig.savefig(sys.argv[1].replace(".pdf",".png"),dpi=150)
lab={"everything":"Everything (408)","perfect":"Perfect","within_policy":"Type-normalised (ours)","within_policy_50":"Type-norm., keep half","within_zero":"Type-norm., no policy","random":"Random","raw_policy":"Raw error"}
print("% LaTeX rows, seeds "+sys.argv[2])
def tri(f,ss): return " / ".join(f(s) for s in ss)
for n,_,_,_ in N:
    ss=[s for s in seeds if s in O and n in O[s]]
    if not ss: continue
    sk=lambda s: O[s][n]["skill"].get("64880640"); w=lambda s: O[s][n]["walk"].get("64880640"); st=lambda s: O[s][n]["steps09"]; lv=lambda s: O[s][n]["last"]
    fs=lambda s: f"{st(s):.1f}" if st(s) else ("$>$64.9" if lv(s)>=64880640 else "--")
    print(f"{lab[n]} & {tri(lambda s: f'{sk(s):.3f}' if sk(s) else '--',ss)} & {tri(lambda s: f'{w(s):.2f}' if w(s) else '--',ss)} & {tri(fs,ss)} \\\\")
