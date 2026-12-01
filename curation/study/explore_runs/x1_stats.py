"""Type-balanced coverage of X1 (exploration, fixed 30 Nov before A or V coverage was seen).
Skill of a motion = min over parts of 1 - error / error of standing still, each clipped to [0, 1], times the share of rollouts that did not fall:
  joint part  e (score) against e of standing still (floor 0.25 = about 10 x the run-to-run noise)
  travel part (reference travels > 0.05 m)  mean position error against standing still's
  turn part   (reference turns > 0.2 rad)   mean heading error against standing still's
Coverage at tau = share of motions with skill >= tau, averaged within a type, then over the 14 types. The area under the curve is the type-balanced mean skill."""
import os
import json, os, glob, re
import numpy as np
R = (os.environ["OPENDUCK_ROOT"]+"/"); E = R + "diag/x1_early/"; LIB = R + "open-duck-curation/data/clips_x1/"
FLOOR, TAUS = 0.25, np.round(np.arange(0.0, 1.001, 0.05), 2)
def still_travel():
    f = E + "still_travel.json"
    if os.path.exists(f): return json.load(open(f))
    L = np.load(LIB + "library.npz"); man = {c["id"]: c for c in json.load(open(LIB + "manifest.json"))["clips"]}; o = {}
    for i in json.load(open(LIB + "eval.json")):
        c = man[i]; k, n = c["index"], c["length"]; p = L["base_pos"][k, :n, :2]; q = L["base_quat"][k, :n]
        y = np.unwrap(np.arctan2(2 * (q[:, 0] * q[:, 3] + q[:, 1] * q[:, 2]), 1 - 2 * (q[:, 2] ** 2 + q[:, 3] ** 2)))
        d = np.linalg.norm(p[1:] - p[0], axis=-1); a = np.abs(np.angle(np.exp(1j * (y[1:] - y[0]))))
        o[i] = dict(type=c["category"], travel=float(np.linalg.norm(p[-1] - p[0])), turn=float(abs(y[-1] - y[0])), pos_still=float(d.mean()), yaw_still=float(a.mean()))
    json.dump(o, open(f, "w")); return o
def e_still():
    f = E + "motion.npz"
    if not os.path.exists(f): return None
    z = np.load(f); cols = list(z["cols"]); ids = list(z["ids"]); m = z["m_still"]; al = m[:, cols.index("alive")]; e = m[:, cols.index("e")]
    tot = np.where(np.isfinite(e), e, 0) * al + 3 * (1 - al)
    ff = z["m_zero"]; return {i: float(t) for i, t in zip(ids, tot)}, {i: float(np.nanmean([x])) for i, x in zip(ids, ff[:, cols.index("e")])}
def skills(clips, st, es):
    o = {}
    for i, c in clips.items():
        s = st[i]; parts = [1 - c["score"] / max(es[i], FLOOR)]
        if s["travel"] > .05: parts.append(1 - c["pos_err"] / s["pos_still"])
        if s["turn"] > .2: parts.append(1 - c["yaw_err"] / s["yaw_still"])
        o[i] = float(np.clip(min(parts), 0, 1) * (1 - c["falls"] / c["rollouts"]))
    return o
def summary(sk, st, clips):
    types = sorted({st[i]["type"] for i in sk}); by = {t: np.array([sk[i] for i in sk if st[i]["type"] == t]) for t in types}
    cov = lambda tau: {t: float((v >= tau).mean()) for t, v in by.items()}
    c5 = cov(.5); done = [i for i in sk if sk[i] >= .5]
    return dict(mean_skill=float(np.mean([v.mean() for v in by.values()])), cov50=float(np.mean(list(c5.values()))), cov70=float(np.mean(list(cov(.7).values()))),
                worst50=min(c5.values()), worst_type=min(c5, key=c5.get), by_type50=c5, n_done=len(done),
                done_e=float(np.mean([clips[i]["score"] for i in done])) if done else float("nan"),
                curve=[float(np.mean(list(cov(t).values()))) for t in TAUS], mean_e=float(np.mean([c["score"] for c in clips.values()])))
def compute():
    st = still_travel(); es = e_still()
    if es is None: return None
    out = {}
    for f in sorted(glob.glob(E + "[AVD]_*.json")):
        r, s = re.match(r"([AVD])_(\d+)\.json", os.path.basename(f)).groups(); c = json.load(open(f))["clips"]
        out.setdefault(s, {})[r] = summary(skills(c, st, es[0]), st, c)
    z = np.load(E + "motion.npz"); cols = list(z["cols"]); ids = list(z["ids"])
    ff = {i: dict(score=es[1][i], pos_err=0, yaw_err=0, falls=0, rollouts=1) for i in ids}  # feed-forward: joints part only (no travel data)
    skf = {i: float(np.clip(1 - ff[i]["score"] / max(es[0][i], FLOOR), 0, 1)) for i in ids}
    return dict(taus=list(TAUS), ckpt=out, e_still=dict(mean=float(np.mean(list(es[0].values()))), min=float(min(es[0].values())), max=float(max(es[0].values())), floored=int(sum(v < FLOOR for v in es[0].values()))), ff_joint_skill=float(np.mean(list(skf.values()))))
if __name__ == "__main__":
    st = still_travel(); print(len(st), "travel", sum(v["travel"] > .05 for v in st.values()), "turn", sum(v["turn"] > .2 for v in st.values()))
    from collections import Counter; print({t: round(float(np.mean([v["pos_still"] for v in st.values() if v["type"] == t])), 3) for t in Counter(v["type"] for v in st.values())})
