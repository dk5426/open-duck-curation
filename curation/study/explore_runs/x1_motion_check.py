"""Does the policy actually move? 210 ordinary clips, 2 rollouts each, for checkpoints and two baselines:
still = hold the home pose (no reference, zero action); zero = feed-forward only (reference replayed, zero action).
Metrics per clip (frames while alive): gain (slope of actual on reference joint motion: 1 follows, 0 no motion), amp
(actual / reference size of the motion), travel and turn (fraction of the reference's net displacement / heading change
done, only for clips that have one), swing (share of foot-frames off the ground / the reference's share), e (the score).
usage: motion_check.py <out.npz> <label>=<ckpt or 'still' or 'zero'> ..."""
import os
import json, os, sys
meta = {"fixes.reset_angvel_body": True, "fixes.vel_at_base": True, "fixes.resample_on_reset": True, "fixes.reset_in_range": True}
os.environ["TRACKING_OVERRIDES"] = json.dumps(meta)
import numpy as np, jax, jax.numpy as jp
C = (os.environ["OPENDUCK_ROOT"]+"/open-duck-curation")
sys.path.insert(0, C + "/curation/eval"); sys.path.insert(0, os.getcwd())
import eval_clips as ev
from playground.open_duck_mini_v2 import tracking
lib = os.environ["CURATION_LIBRARY"]
ids = json.load(open(lib + "/eval.json")); man = {c["id"]: c for c in json.load(open(lib + "/manifest.json"))["clips"]}
R = 2; n = len(ids)
env = tracking.Tracking(clip_ids=ids)
clips = jp.repeat(jp.arange(n), R)
nq = env.mjx_model.nq
def roll(policy, still):
    with env._config.unlocked(): env._config.ref_feedforward = not still
    reset = jax.jit(jax.vmap(lambda k, c: env.reset_to(k, c, 0)))
    st = reset(jax.random.split(jax.random.PRNGKey(0), n * R), clips)
    q0 = np.asarray(st.data.qpos)
    def step(carry, _):
        st, alive, key = carry; key, k = jax.random.split(key)
        a, _ = jax.vmap(policy)(st.obs, jax.random.split(k, n * R))
        nst = jax.vmap(env.step)(st, a)
        o = dict(q=jax.vmap(env.get_actuator_joints_qpos)(nst.data.qpos), qpos=nst.data.qpos, xy=nst.data.qpos[:, :2], yaw=ev.yaw_of(nst.data.qpos[:, 3:7]),
                 con=jax.vmap(env._feet_contact)(nst.data), alive=alive,
                 e=nst.metrics["err/legs_rms"] / .10 + nst.metrics["err/keypoints"] / .02, vel=nst.metrics["err/lin_vel"])
        return (nst, alive * (1 - nst.done), key), o
    out = jax.jit(lambda s: jax.lax.scan(step, (s, jp.ones(n * R), jax.random.PRNGKey(1)), None, length=env._T - 1)[1])(st)
    return q0, {k: np.asarray(v) for k, v in out.items()}
yawnp = lambda q: np.arctan2(2*(q[...,0]*q[...,3]+q[...,1]*q[...,2]), 1-2*(q[...,2]**2+q[...,3]**2))
RQ = np.asarray(env._ref_q); RP = np.asarray(env._ref_pos); RY = np.unwrap(yawnp(np.asarray(env._ref_quat)), axis=1); RC = np.asarray(env._ref_contacts); RL = np.asarray(env._ref_len)
def metrics(q0, o):
    rows = []
    for ci in range(n):
        L = int(RL[ci]); rq = RQ[ci, 1:L]; mv = rq.std(0) > .02
        g, a, tr, tu, sw, e, al, v = [], [], [], [], [], [], [], []
        for r in (ci * R, ci * R + 1):
            m = o["alive"][:L - 1, r] > .5; k = int(m.sum())
            if k < 10: al.append(0.); continue
            q, ref = o["q"][:L - 1, r][m], rq[m]
            if mv.any():
                dq, dr = q[:, mv] - q[:, mv].mean(0), ref[:, mv] - ref[:, mv].mean(0)
                g.append((dq * dr).sum() / (dr ** 2).sum()); a.append(np.sqrt((dq ** 2).sum() / (dr ** 2).sum()))
            dR = RP[ci, L - 1, :2] - RP[ci, 0, :2]
            if k >= L - 2:  # stayed up to the end
                rot = yawnp(q0[r, 3:7]) - RY[ci, 0]; c, s = np.cos(rot), np.sin(rot)
                d = o["xy"][L - 2, r] - q0[r, :2]; d = np.array([c * d[0] + s * d[1], -s * d[0] + c * d[1]])
                if np.linalg.norm(dR) > .05: tr.append(float(d @ dR / (dR @ dR)))
                dy = RY[ci, L - 1] - RY[ci, 0]; ry = np.unwrap(o["yaw"][:L - 1, r])
                if abs(dy) > .2: tu.append(float((ry[-1] - ry[0]) / dy))
            rs = (RC[ci, 1:L] < .5).mean(); sws = (o["con"][:L - 1, r][m] < .5).mean()
            if rs > .05: sw.append(sws / rs)
            e.append(float(o["e"][:L - 1, r][m].mean())); v.append(float(o["vel"][:L - 1, r][m].mean())); al.append(k / (L - 1))
        f = lambda x: float(np.mean(x)) if len(x) else float("nan")
        rows.append([f(g), f(a), f(tr), f(tu), f(sw), f(e), f(al), f(v)])
    return np.array(rows)
COL = ["gain", "amp", "travel", "turn", "swing", "e", "alive", "vel_err"]
T = man[ids[0]]["category"]; types = [man[i]["category"] for i in ids]; res = {}; qsave = {}
for arg in sys.argv[2:]:
    name, ck = arg.split("=", 1); still = ck == "still"
    pol = (lambda o, k: (jp.zeros(env.action_size), None)) if ck in ("still", "zero") else ev.load_policy(ck, env)
    q0, o = roll(pol, still); res[name] = metrics(q0, o); qsave[name] = (o["qpos"][:, ::R].astype(np.float32), q0[::R].astype(np.float32), o["alive"][:, ::R])
    print("done", name, flush=True)
np.savez(sys.argv[1], ids=np.array(ids), types=np.array(types), cols=np.array(COL), **{f"m_{k}": v for k, v in res.items()},
         **{f"q_{k}": v[0] for k, v in qsave.items()}, **{f"q0_{k}": v[1] for k, v in qsave.items()}, **{f"al_{k}": v[2] for k, v in qsave.items()})
print("%-12s" % "ALL", *["%8s" % c for c in COL])
for k, v in res.items(): print("%-12s" % k, *["%8.3f" % x for x in np.nanmean(v, 0)])
print("by type: gain / amp / travel / turn / swing")
for t in sorted(set(types)):
    s = np.array([x == t for x in types])
    for k, v in res.items():
        with np.errstate(all="ignore"): w = np.nanmean(v[s], 0)
        print("%-14s %-12s" % (t, k), *["%8.2f" % x for x in w])
