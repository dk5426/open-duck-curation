"""Gradient alignment between clip groups and the exam clips (PREREG v3, 2026-11-29d). Policy gradient of the PPO
objective (mean log-probability x GAE advantage, as in training but without domain randomisation) per group of clips,
in independent batches, at several checkpoints of one run; the first-order effect of a training step on group c on the
exam is proportional to <g_c, g_exam>.

  cd Open_Duck_Playground && CURATION_LIBRARY=<lib> .venv/bin/python ../open-duck-curation/curation/analysis/grad_alignment.py \\
      --run <run dir> --groups groups.json --exam exam --out grad.npz
"""
import argparse
import json
import os
import sys

import jax
import jax.flatten_util
import jax.numpy as jp
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "eval"))
sys.path.insert(0, os.getcwd())
from brax.training.acme import running_statistics  # noqa: E402
from brax.training.agents.ppo import networks as ppo_networks  # noqa: E402
from eval_clips import restore_params  # noqa: E402
from mujoco_playground.config import locomotion_params  # noqa: E402

from playground.open_duck_mini_v2 import tracking  # noqa: E402

T, GAMMA, LAM = 60, 0.97, 0.95


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--groups", required=True, help="JSON {group: [clip ids]}")
    p.add_argument("--steps", type=int, nargs="+", default=[14, 43, 101, 202], help="checkpoints nearest these (M steps)")
    p.add_argument("--batches", type=int, default=16)
    p.add_argument("--envs", type=int, default=1024)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    groups = json.load(open(a.groups))
    ids = sorted({i for g in groups.values() for i in g})
    pos = {i: k for k, i in enumerate(ids)}
    env = tracking.Tracking(clip_ids=ids)
    ppo = locomotion_params.brax_ppo_config("BerkeleyHumanoidJoystickFlatTerrain")
    nets = ppo_networks.make_ppo_networks(env.observation_size, env.action_size,
                                          preprocess_observations_fn=running_statistics.normalize, **ppo.network_factory)
    dist = nets.parametric_action_distribution
    L = jp.array(env._ref_len)
    cks = {int(x.rsplit("_", 1)[1]): x for x in os.listdir(a.run) if x[:4].isdigit() and not x.endswith(".onnx")}
    reset, step = jax.vmap(env.reset_to), jax.vmap(env.step)

    def rollout(norm, pol, val, clips, key):
        k0, k1, k2 = jax.random.split(key, 3)
        n = clips.shape[0]
        start = jp.floor(jax.random.uniform(k0, (n,)) * jp.maximum(L[clips] - T, 1)).astype(jp.int32)
        st = reset(jax.random.split(k1, n), clips, start)

        def one(carry, k):
            st, alive = carry
            logits = nets.policy_network.apply(norm, pol, st.obs)
            raw = dist.sample_no_postprocessing(logits, k)
            v = nets.value_network.apply(norm, val, st.obs)
            nst = step(st, dist.postprocess(raw))
            rec = dict(obs=st.obs["state"], raw=raw, v=v, r=nst.reward, done=nst.done, alive=alive)
            return (nst, alive * (1.0 - nst.done)), rec

        (st, alive), rec = jax.lax.scan(one, (st, jp.ones(n)), jax.random.split(k2, T))
        vT = nets.value_network.apply(norm, val, st.obs)
        nv = jp.concatenate([rec["v"][1:], vT[None]])
        delta = rec["r"] + GAMMA * (1 - rec["done"]) * nv - rec["v"]

        def back(acc, x):
            d, dn = x
            acc = d + GAMMA * LAM * (1 - dn) * acc
            return acc, acc

        _, adv = jax.lax.scan(back, jp.zeros(n), (delta, rec["done"]), reverse=True)
        return rec, adv

    def loss(pol, norm, rec, adv):
        logits = nets.policy_network.apply(norm, pol, {"state": rec["obs"], "privileged_state": jp.zeros(rec["obs"].shape[:-1] + (env.observation_size["privileged_state"][0],))})
        lp = dist.log_prob(logits, rec["raw"])
        w = rec["alive"]
        return jp.sum(lp * jax.lax.stop_gradient(adv) * w) / jp.sum(w)

    @jax.jit
    def batch_grad(norm, pol, val, clips, key):
        rec, adv = rollout(norm, pol, val, clips, key)
        g = jax.grad(loss)(pol, norm, rec, adv)
        w = rec["alive"]
        stats = jp.array([jp.sum(rec["r"] * w) / jp.sum(w), jp.sum(adv * w) / jp.sum(w), jp.mean(jp.any(rec["done"] > 0, 0))])
        return jax.flatten_util.ravel_pytree(g)[0], stats

    res, meta = {}, {"steps": [], "groups": list(groups)}
    for want in a.steps:
        s = min(cks, key=lambda x: abs(x - want * 1_000_000))
        norm, pol, val = restore_params(os.path.join(a.run, cks[s]))[:3]
        if isinstance(norm, dict):
            norm = running_statistics.RunningStatisticsState(**norm)
        meta["steps"].append(s)
        for gi, (name, gids) in enumerate(groups.items()):
            idx = np.array([pos[i] for i in gids])
            G, ST = [], []
            for b in range(a.batches):
                rng = np.random.default_rng([s % 1_000_003, gi, b])
                clips = jp.array(idx[rng.permutation(a.envs) % len(idx)])
                g, st_ = batch_grad(norm, pol, val, clips, jax.random.PRNGKey(int(rng.integers(2**31))))
                G.append(np.asarray(g, dtype=np.float32))
                ST.append(np.asarray(st_))
            res[f"{s}|{name}"] = np.stack(G)
            res[f"{s}|{name}|stats"] = np.stack(ST)
            print(f"{s / 1e6:.0f}M {name:14s} |g| {np.linalg.norm(np.mean(G, 0)):.4f} mean reward {np.mean(ST, 0)[0]:.4f} "
                  f"episodes ended {np.mean(ST, 0)[2]:.2f} finite {np.isfinite(G).all()}", flush=True)
    np.savez(a.out, meta=json.dumps(meta), **res)
    print("GRAD DONE")


if __name__ == "__main__":
    main()
