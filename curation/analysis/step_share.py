"""What share of training steps each group of clips gets. Runs the training env and its sampler (CURATION_CLIPS,
CURATION_WEIGHTS, auto-reset, the run's recorded overrides) with a checkpoint's stochastic policy and counts the steps by
clip. Sampling weights set how often an episode STARTS on a clip; a clip that ends early (a fall) gets fewer steps, so
the step share has to be measured.

  cd Open_Duck_Playground && CURATION_LIBRARY=<lib> CURATION_CLIPS=<ids.json> CURATION_WEIGHTS=<weights.json> \\
      .venv/bin/python ../open-duck-curation/curation/analysis/step_share.py --ckpt <dir> --groups groups.json --out share.json
"""
import argparse
import json
import os
import sys

import jax
import jax.numpy as jp
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "eval"))
sys.path.insert(0, os.getcwd())
from brax.training.acme import running_statistics  # noqa: E402
from brax.training.agents.ppo import networks as ppo_networks  # noqa: E402
from eval_clips import learner_meta, restore_params  # noqa: E402
from mujoco_playground._src import wrapper  # noqa: E402
from mujoco_playground.config import locomotion_params  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ckpt", required=True)
    p.add_argument("--groups", required=True, help="JSON {group: [clip ids]}")
    p.add_argument("--envs", type=int, default=2048)
    p.add_argument("--steps", type=int, default=600, help="counted after a burn-in of 200")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    meta = learner_meta(a.ckpt)
    if meta and meta.get("tracking_overrides"):
        os.environ["TRACKING_OVERRIDES"] = json.dumps(meta["tracking_overrides"])
    from playground.open_duck_mini_v2 import tracking
    lib_man = tracking.load_library()[1]
    idx = tracking.select_clips(lib_man)
    ids = [{c["index"]: c["id"] for c in lib_man["clips"]}[int(i)] for i in idx]
    env = tracking.Tracking()
    assert env._n_clips == len(ids)
    ppo = locomotion_params.brax_ppo_config("BerkeleyHumanoidJoystickFlatTerrain")
    nets = ppo_networks.make_ppo_networks(env.observation_size, env.action_size,
                                          preprocess_observations_fn=running_statistics.normalize, **ppo.network_factory)
    norm, pol = restore_params(a.ckpt)[:2]
    if isinstance(norm, dict):
        norm = running_statistics.RunningStatisticsState(**norm)
    act = ppo_networks.make_inference_fn(nets)((norm, pol), deterministic=False)
    e = wrapper.wrap_for_brax_training(env, episode_length=ppo.episode_length, action_repeat=1)

    def one(st, k):
        c = st.info["clip"]
        st = e.step(st, act(st.obs, k)[0])
        return st, (jp.zeros(len(ids)).at[c].add(1.0), jp.zeros(len(ids)).at[c].add(st.done))

    st = jax.jit(e.reset)(jax.random.split(jax.random.PRNGKey(0), a.envs))
    run = jax.jit(lambda st, ks: jax.lax.scan(one, st, ks))
    st, _ = run(st, jax.random.split(jax.random.PRNGKey(1), 200))
    st, (n, ends) = run(st, jax.random.split(jax.random.PRNGKey(2), a.steps))
    n, ends = np.asarray(n.sum(0)), np.asarray(ends.sum(0))
    pos = {i: k for k, i in enumerate(ids)}
    draw = np.asarray(env._clip_p) if env._clip_p is not None else np.full(len(ids), 1 / len(ids))
    out = {}
    for g, gids in json.load(open(a.groups)).items():
        k = [pos[i] for i in gids if i in pos]
        out[g] = {"clips": len(k), "episode_share": float(draw[k].sum()), "step_share": float(n[k].sum() / n.sum()),
                  "steps_per_episode": float(n[k].sum() / max(ends[k].sum(), 1))}
        print(f"{g:16s} {len(k):4d} clips  drawn {100 * out[g]['episode_share']:5.1f}% of episodes  "
              f"{100 * out[g]['step_share']:5.1f}% of steps  {out[g]['steps_per_episode']:.0f} steps per episode")
    json.dump(out, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
