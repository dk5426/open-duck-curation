"""S3.7 per-clip evaluator for tracking policies (and S4.2 scoring).

Runs the training env itself (playground/open_duck_mini_v2/tracking.py, same observations, physics, noise and action
delay) with a trained checkpoint, deterministic actions, every requested clip from frame 0, R rollouts per clip
(different seeds: domain randomization off by default, observation noise and action delay on). Per clip:
  completion   mean fraction of the clip played before a fall
  falls        rollouts that fell
  legs_rms / head_rms (rad), keypoints (m, mean body-frame distance), lin_vel (m/s), yaw_rate (rad/s): means over the
               frames played
  torque_sat   fraction of steps with any actuator at >= 95% of its torque limit
  joint_lim    fraction of steps with any joint within 0.02 rad of its range end
  score        PREREG P.2 draft: mean over the WHOLE clip of (legs_rms / tau_dof + keypoints / tau_key); each frame after a
               fall counts E_FAIL. Lower is better.
  pos_err / yaw_err (m, rad): where the robot is against where the clip goes. Mean over the frames played of the base xy
               distance and the heading difference to the reference, both taken relative to the start (the reference
               turned by the random start yaw). The score above is blind to these (it is body-relative).
  score_v2     score plus pos_err / tau_pos + yaw_err / tau_yaw per frame, same fall rule (judging only, not selection)
  tilt_err (rad): angle between the robot's and the reference's gravity direction in the body frame (whole-body roll /
               pitch, heading-free). Joints and body-frame keypoints are blind to it: tipping onto a foot the clip holds
               up keeps every joint on target.
  score_v3     score_v2 plus tilt_err / tau_tilt per frame, same fall rule (judging only)
  score_v4     score_v3 with every frame capped at E_FAIL before the fall rule, so falling never scores better than
               staying up (score_v3 is not monotone: a drifting clip can average above E_FAIL; pipeline v4 audit)
  score_alive  legs_rms / tau_dof + keypoints / tau_key over the frames played only: tracking quality with the falls
               taken out (the falls are in completion / falls)
  action_rate  mean over the frames played of sum((a_t - a_{t-1})^2) of the policy action (training cost term, unscaled)
  foot_slip    mean over the frames played of the summed squared xy speed (m^2/s^2) of the feet in contact (training
               cost term, unscaled)
  height_err (m): mean over the frames played of |base height - reference base height|; joints, body-frame keypoints
               and tilt are blind to it (a hop that never leaves the floor keeps them all on target)

  cd Open_Duck_Playground && .venv/bin/python ../open-duck-curation/curation/eval/eval_clips.py \
      --ckpt <run>/<checkpoint dir> --clips all|train|val|test|<ids.json> --rollouts 10 --out scores.json [--dr]

--dr runs every rollout under the training domain randomization (tracking.make_randomizer: friction, floor surface,
masses, torso CoM, joint offsets and gains), one random model per rollout.

Perturbation notes (pipeline v4 audit): --friction 0.6 gives floor mu 0.36, which is INSIDE the training range
U(0.25, 1.0), so it tests the nominal policy at a low friction it trained on, not an unseen one. --push kicks along the
world y axis by default, and the start yaw is random, so its direction relative to the robot is random; --push-frame
body kicks along the robot's own lateral axis instead. A run trained with TRACKING_OVERRIDES (e.g. pipeline v4's
"fixes.*" switches) records them in learner.json next to its checkpoints, and this evaluator applies them.
"""

import argparse
import functools
import json
import os
import sys

import jax
import jax.numpy as jp
import numpy as np

sys.path.insert(0, os.getcwd())
from brax.training.agents.ppo import networks as ppo_networks  # noqa: E402
from mujoco_playground.config import locomotion_params  # noqa: E402
from orbax import checkpoint as ocp  # noqa: E402

from playground.open_duck_mini_v2 import tracking  # noqa: E402

TAU_DOF, TAU_KEY, E_FAIL = 0.10, 0.02, 3.0
TAU_POS, TAU_YAW, TAU_TILT = 0.05, 0.2, 0.1  # m, rad, rad
PUSH_T = 1.5  # s, P.7


def clip_ids(man, which):
    if which in ("all", "train", "val", "test"):
        return [c["id"] for c in man["clips"] if which == "all" or c["split"] == which]
    return json.load(open(which))


def restore_params(ckpt):
    """Restore a brax PPO checkpoint saved on a GPU onto whatever device this process has (CPU included)."""
    path = os.path.abspath(ckpt)
    ckptr = ocp.PyTreeCheckpointer()
    meta = ckptr.metadata(path)
    meta = getattr(meta, "item_metadata", meta)
    meta = getattr(meta, "tree", meta)
    shard = jax.sharding.SingleDeviceSharding(jax.devices()[0])
    is_leaf = lambda x: hasattr(x, "shape") and hasattr(x, "dtype")  # noqa: E731
    rargs = jax.tree_util.tree_map(lambda m: ocp.ArrayRestoreArgs(sharding=shard), meta, is_leaf=is_leaf)
    return ckptr.restore(path, restore_args=rargs)


def learner_meta(ckpt):
    """learner.json of a Phase 2 run (curation/study/train_alt.py), or None for a Phase 1 PPO run."""
    f = os.path.join(os.path.dirname(os.path.abspath(ckpt)), "learner.json")
    return json.load(open(f)) if os.path.exists(f) else None


def load_policy(ckpt, env):
    meta = learner_meta(ckpt)
    if meta and meta["learner"] in ("sac", "ars", "fasttd3", "fastsac"):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "study"))
        from train_alt import load_alt_policy
        return load_alt_policy(ckpt, env, meta)
    # PPO, PPO without feed-forward and the DAgger student ([normalizer, policy]) share PPO's policy network
    ppo = locomotion_params.brax_ppo_config("BerkeleyHumanoidJoystickFlatTerrain")
    nets = ppo_networks.make_ppo_networks(env.observation_size, env.action_size,
                                          preprocess_observations_fn=__import__("brax.training.acme.running_statistics",
                                                                                fromlist=["normalize"]).normalize,
                                          **ppo.network_factory)
    params = restore_params(ckpt)
    from brax.training.acme import running_statistics
    norm = params[0]
    if isinstance(norm, dict):  # restored without a target: rebuild the normalizer state object
        norm = running_statistics.RunningStatisticsState(**norm)
    make = ppo_networks.make_inference_fn(nets)
    return make((norm, params[1]), deterministic=True)


def yaw_of(q):
    """Heading of (w, x, y, z) quaternions (last axis)."""
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return jp.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def gravity_body(q):
    """World -z in the body frame of (w, x, y, z) quaternions (last axis): R^T (0, 0, -1)."""
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    return -jp.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1)


def evaluate(ckpt, ids, rollouts, seed=0, push=0.0, friction=1.0, dr=False, push_body=False):
    """push: base-velocity kick (m/s) at t = PUSH_T, +y on even rollouts and -y on odd ones (P.7), along world y or,
    with push_body, along the robot's own lateral axis;
    friction: scale on every geom's friction; dr: one training-randomized model per rollout."""
    env = tracking.Tracking(clip_ids=ids)
    if friction != 1.0:
        env._mjx_model = env._mjx_model.replace(geom_friction=env._mjx_model.geom_friction.at[:, 0].multiply(friction))
    policy = load_policy(ckpt, env)
    n = len(ids)
    clips = jp.repeat(jp.arange(n), rollouts)
    keys = jax.random.split(jax.random.PRNGKey(seed), n * rollouts)
    if dr:  # as mujoco_playground's BraxDomainRandomizationVmapWrapper, with reset_to instead of reset
        base = env._mjx_model
        dr_keys = jax.random.split(jax.random.PRNGKey(seed + 2), n * rollouts)
        model_v, in_axes = tracking.make_randomizer(env.mj_model)(base, rng=dr_keys)

        def in_model(mm, f, *x):
            env._mjx_model = mm
            try:
                return f(*x)
            finally:
                env._mjx_model = base

        reset = jax.jit(lambda k, c: jax.vmap(lambda mm, k, c: in_model(mm, env.reset_to, k, c, 0),
                                              in_axes=[in_axes, 0, 0])(model_v, k, c))
        vstep = lambda st, a: jax.vmap(lambda mm, s, a: in_model(mm, env.step, s, a),  # noqa: E731
                                       in_axes=[in_axes, 0, 0])(model_v, st, a)
    else:
        reset = jax.jit(jax.vmap(lambda k, c: env.reset_to(k, c, 0)))
        vstep = jax.vmap(env.step)
    T = env._T

    m = env._mj_model
    fmax = jp.array(m.actuator_forcerange[:, 1])
    lo, hi = env._ctrl_lo, env._ctrl_hi

    kick = jp.where(jp.arange(n * rollouts) % 2 == 0, push, -push)
    k_push = int(round(PUSH_T / env.dt))

    def one_step(carry, t):
        st, alive, key = carry
        kt = jp.where(t == k_push, kick, 0.0)
        if push_body:  # the body's lateral (y) axis in the world: (-sin yaw, cos yaw)
            yw = yaw_of(st.data.qpos[:, 3:7])
            qvel = st.data.qvel.at[:, 0].add(-jp.sin(yw) * kt).at[:, 1].add(jp.cos(yw) * kt)
        else:
            qvel = st.data.qvel.at[:, 1].add(kt)
        st = st.replace(data=st.data.replace(qvel=qvel))
        key, kp = jax.random.split(key)
        act, _ = jax.vmap(policy)(st.obs, jax.random.split(kp, st.obs["state"].shape[0]))
        nst = vstep(st, act)
        q = jax.vmap(env.get_actuator_joints_qpos)(nst.data.qpos)
        rec = {k: nst.metrics[k] for k in ("err/legs_rms", "err/head_rms", "err/keypoints", "err/lin_vel", "err/yaw_rate")}
        rec["fell"] = nst.metrics["cost/termination"]
        rec["action_rate"] = nst.metrics["cost/action_rate"]
        rec["foot_slip"] = nst.metrics["cost/foot_slip"]
        rec["z"] = nst.data.qpos[:, 2]
        rec["torque_sat"] = jp.any(jp.abs(nst.data.actuator_force) >= 0.95 * fmax, axis=-1).astype(jp.float32)
        rec["joint_lim"] = jp.any((q < lo + 0.02) | (q > hi - 0.02), axis=-1).astype(jp.float32)
        rec["alive"] = alive
        rec["xy"] = nst.data.qpos[:, :2]
        rec["yaw"] = yaw_of(nst.data.qpos[:, 3:7])
        rec["grav"] = gravity_body(nst.data.qpos[:, 3:7])
        alive = alive * (1.0 - nst.done)
        return (nst, alive, key), rec

    st = reset(keys, clips)
    xy0, yaw0 = np.asarray(st.data.qpos[:, :2]), np.asarray(yaw_of(st.data.qpos[:, 3:7]))
    ref_xy = np.asarray(env._ref_pos[..., :2])  # (clips, frames, 2)
    ref_yaw = np.unwrap(np.asarray(yaw_of(env._ref_quat)), axis=1)
    ref_grav = np.asarray(gravity_body(env._ref_quat))
    ref_z = np.asarray(env._ref_pos[..., 2])
    run = jax.jit(lambda st: jax.lax.scan(one_step, (st, jp.ones(n * rollouts), jax.random.PRNGKey(seed + 1)), jp.arange(T - 1))[1])
    rec = jax.tree_util.tree_map(np.asarray, run(st))  # (T-1, n*R)
    L = np.asarray(env._ref_len)[np.asarray(clips)] - 1
    out = {}
    for ci, cid in enumerate(ids):
        sel = np.where(np.asarray(clips) == ci)[0]
        per = []
        for r in sel:
            Lr = int(L[r])
            alive = rec["alive"][:Lr, r] > 0.5
            played = int(alive.sum())
            fell = bool(rec["fell"][:Lr, r][alive].max() > 0.5) if played else True
            e = rec["err/legs_rms"][:Lr, r] / TAU_DOF + rec["err/keypoints"][:Lr, r] / TAU_KEY
            # rollout r starts at the reference's frame 0 turned by its random yaw; scan step t is frame t + 1
            rot = yaw0[r] - ref_yaw[ci, 0]
            c, s = np.cos(rot), np.sin(rot)
            d = ref_xy[ci, 1:Lr + 1] - ref_xy[ci, 0]
            want = xy0[r] + np.stack([c * d[:, 0] - s * d[:, 1], s * d[:, 0] + c * d[:, 1]], -1)
            e_pos = np.linalg.norm(rec["xy"][:Lr, r] - want, axis=-1)
            e_yaw = np.abs(np.angle(np.exp(1j * (rec["yaw"][:Lr, r] - ref_yaw[ci, 1:Lr + 1] - rot))))
            e_tilt = np.arccos(np.clip(np.sum(rec["grav"][:Lr, r] * ref_grav[ci, 1:Lr + 1], -1), -1.0, 1.0))
            e_h = np.abs(rec["z"][:Lr, r] - ref_z[ci, 1:Lr + 1])
            nan = float("nan")
            extra = dict(score_alive=float(e[alive].mean()) if played else nan,
                         height_err=float(e_h[alive].mean()) if played else nan,
                         **{k: float(rec[k][:Lr, r][alive].mean()) if played else nan for k in ("action_rate", "foot_slip")})
            e2 = e + e_pos / TAU_POS + e_yaw / TAU_YAW
            e3 = e2 + e_tilt / TAU_TILT
            e4 = np.minimum(e3, E_FAIL)
            e, e2, e3, e4 = (np.where(alive, x, E_FAIL) for x in (e, e2, e3, e4))
            if fell:  # the fall step itself and everything after it
                for x in (e, e2, e3, e4):
                    x[max(played - 1, 0):] = E_FAIL
            per.append(dict(completion=played / Lr, fell=fell, score=float(e.mean()), score_v2=float(e2.mean()),
                            score_v3=float(e3.mean()), score_v4=float(e4.mean()), tilt_err=float(e_tilt[alive].mean()) if played else float("nan"),
                            pos_err=float(e_pos[alive].mean()) if played else float("nan"),
                            yaw_err=float(e_yaw[alive].mean()) if played else float("nan"),
                            **{k.split("/")[-1]: float(rec[k][:Lr, r][alive].mean()) if played else float("nan")
                               for k in ("err/legs_rms", "err/head_rms", "err/keypoints", "err/lin_vel", "err/yaw_rate")},
                            torque_sat=float(rec["torque_sat"][:Lr, r][alive].mean()) if played else float("nan"),
                            joint_lim=float(rec["joint_lim"][:Lr, r][alive].mean()) if played else float("nan"), **extra))
        agg = {k: float(np.nanmean([p[k] for p in per])) for k in per[0] if k != "fell"}
        agg["falls"] = int(sum(p["fell"] for p in per))
        agg["rollouts"] = len(per)
        out[cid] = agg
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ckpt", required=True)
    p.add_argument("--clips", default="all")
    p.add_argument("--rollouts", type=int, default=10)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--push", type=float, default=0.0, help="lateral kick (m/s) at t = 1.5 s (P.7)")
    p.add_argument("--friction", type=float, default=1.0, help="friction scale (P.7: 0.6)")
    p.add_argument("--dr", action="store_true", help="training domain randomization, one model per rollout")
    p.add_argument("--push-frame", choices=("world", "body"), default="world",
                   help="push along world y (default, as every earlier result) or the robot's lateral axis")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    meta = learner_meta(a.ckpt)
    if meta and meta.get("tracking_overrides"):  # e.g. PPO without feed-forward: the env it was trained in
        os.environ["TRACKING_OVERRIDES"] = json.dumps(meta["tracking_overrides"])
    _, man = tracking.load_library()
    ids = clip_ids(man, a.clips)
    res = evaluate(a.ckpt, ids, a.rollouts, a.seed, a.push, a.friction, a.dr, a.push_frame == "body")
    cat = {c["id"]: (c["category"], c["split"]) for c in man["clips"]}
    print(f"{'clip':52s} {'split':5s} {'compl':>6s} {'falls':>5s} {'legs':>6s} {'kp cm':>6s} {'vel':>6s} {'yaw':>6s} {'pos cm':>6s} {'hdg':>6s} {'tilt':>6s} {'score':>6s} {'v2':>6s} {'v3':>6s}")
    for cid, r in sorted(res.items(), key=lambda kv: kv[1]["score"]):
        print(f"{cid[:52]:52s} {cat[cid][1]:5s} {r['completion']:6.2f} {r['falls']:3d}/{r['rollouts']:<2d} {r['legs_rms']:6.3f} "
              f"{100 * r['keypoints']:6.2f} {r['lin_vel']:6.3f} {r['yaw_rate']:6.3f} "
              f"{100 * r['pos_err']:6.2f} {r['yaw_err']:6.3f} {r['tilt_err']:6.3f} {r['score']:6.2f} {r['score_v2']:6.2f} {r['score_v3']:6.2f}")
    json.dump({"ckpt": "/".join(os.path.abspath(a.ckpt).split("/")[-2:]), "tau_dof": TAU_DOF, "tau_key": TAU_KEY, "e_fail": E_FAIL,
               "tau_pos": TAU_POS, "tau_yaw": TAU_YAW, "tau_tilt": TAU_TILT,
               "rollouts": a.rollouts, "push_m_s": a.push, "push_frame": a.push_frame, "friction_scale": a.friction, "dr": a.dr,
               "tracking_overrides": json.loads(os.environ.get("TRACKING_OVERRIDES", "{}")), "clips": res}, open(a.out, "w"), indent=1)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
