"""Train FastTD3 or FastSAC on the tracking env from scratch or continued from a saved policy (Phase 2 of the early type-normalised
selection). Same env, clip list, randomization and observation as the PPO runs; one script for both learners so the arms differ
only in the clip list.

  TRAIN_ENTRY=<this file> launch_train.sh <gpu> <run> <env steps> --learner fasttd3|fastsac --seed S [--restore <pt>]
The launcher passes --task, --num_timesteps (the env steps of THIS run) and --output_dir. A restored run starts at the step of
the checkpoint (env steps = vector steps x 1024), so the checkpoints are named by the total steps. The networks and the
normalisers are restored, the optimisers are new (as in the PPO arms), and the replay buffer is refilled with the restored
policy for WARMUP vector steps before the first update. Checkpoints: models/<step>.pt and <date>_<env steps>/<actor>.npz every
SAVE_EVERY env steps, plus the start and the end.

Runs in two parts: this file starts in the Playground venv (launch_train.sh), and re-executes itself in FastTD3's venv.
"""
import argparse
import glob
import json
import os
import sys
import time

SAVE_EVERY = 3604480  # env steps, as PPO's checkpoint spacing; 3520 vector steps of 1024 environments
WARMUP = 128  # vector steps of data before the first update after a restore
HERE = os.path.dirname(os.path.abspath(__file__))


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--learner", required=True, choices=["fasttd3", "fastsac"])
    p.add_argument("--task", default="flat_terrain_backlash")
    p.add_argument("--env", default="tracking")
    p.add_argument("--num_timesteps", type=int, required=True, help="env steps of this run (added to the restored step)")
    p.add_argument("--output_dir", required=True)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--restore", default=None, help="models/<step>.pt of a run of the same learner")
    p.add_argument("--restore_checkpoint_path", default=None, help="unused; the launcher may pass it")
    p.add_argument("--num_envs", type=int, default=1024)
    p.add_argument("--save_every", type=int, default=SAVE_EVERY, help="env steps")
    p.add_argument("--warmup", type=int, default=WARMUP)
    p.add_argument("--cpu", action="store_true", help="smoke tests only")
    p.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    return p.parse_args()


def step_of(pt):
    """Env steps of a checkpoint: models/<env steps>.pt."""
    return int(os.path.basename(pt)[:-3])


def fasttd3(a, over):
    sys.path.insert(0, os.environ["FASTTD3_SRC"])
    sys.path.insert(0, HERE)
    import fasttd3_duck as d
    import types
    mod = types.ModuleType("environments.mujoco_playground_env")
    mod.make_env = d.make_env_factory(a.task, a.num_envs)
    import environments  # noqa: F401
    sys.modules["environments.mujoco_playground_env"] = mod
    start = step_of(a.restore) // a.num_envs if a.restore else 0
    iters = -(-a.num_timesteps // a.num_envs)
    every = max(a.save_every // a.num_envs, 1)
    flags = {"env_name": "OpenDuckTracking", "exp_name": "phase2", "seed": a.seed, "num_envs": a.num_envs,
             "num_eval_envs": 256, "buffer_size": 2048, "total_timesteps": start + iters, "eval_interval": max(iters // 5, 1),
             "render_interval": 0, "save_interval": every, "use_wandb": False, "compile": False, **over}
    if a.restore:
        flags["checkpoint_path"] = os.path.abspath(a.restore)
        flags["learning_starts"] = start + a.warmup
    if a.cpu:
        flags["cuda"] = False
    sys.argv = ["train.py"]
    for k, v in flags.items():
        sys.argv += [f"--{k}" if v else f"--no-{k}"] if isinstance(v, bool) else [f"--{k}", str(v)]
    from hyperparams import get_args
    hp = vars(get_args())
    cwd = os.getcwd()
    os.chdir(a.output_dir)
    import train as fasttd3_train
    fasttd3_train.main()
    os.chdir(cwd)
    found = {}
    for pt in glob.glob(os.path.join(a.output_dir, "models", "*.pt")):
        b = os.path.basename(pt)[:-3]
        if b.endswith("_final"):
            found.setdefault(start + iters, pt)
        else:
            s = int(b.rsplit("_", 1)[1])
            if s >= start:
                found[s] = pt
    if a.restore:
        found[start] = a.restore
    for s, pt in sorted(found.items()):
        if s % every and s != start + iters:
            continue
        out = os.path.join(a.output_dir, "models", f"{s * a.num_envs}.pt")
        if os.path.abspath(pt) != out:
            import shutil
            shutil.copyfile(pt, out)
        d.export_actor(pt, a.output_dir, s * a.num_envs)
    return dict(vector_steps=start + iters, start_step=start * a.num_envs, num_envs=a.num_envs,
                hyperparameters={k: v if isinstance(v, (int, float, str, bool, type(None))) else str(v) for k, v in hp.items()})


def fastsac(a, over):
    sys.path.insert(0, HERE)
    import fastsac_duck as d
    import numpy as np
    import torch
    hp = {**d.HP, "num_envs": a.num_envs, **over}
    unknown = set(hp) - set(d.HP)
    assert not unknown, f"unknown FastSAC hyperparameters {unknown}"
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    ne = a.num_envs
    dev = torch.device("cpu" if a.cpu else "cuda")
    iters = -(-a.num_timesteps // ne)
    every = max(a.save_every // ne, 1)
    start = step_of(a.restore) // ne if a.restore else 0
    env, eval_env, _ = d.make_env_factory(a.task, ne)("OpenDuckTracking", a.seed, ne, hp["num_eval_envs"], 0)
    agent = d.FastSAC(hp, env.num_obs, env.num_privileged_obs, env.num_actions, dev)
    if a.restore:
        c = torch.load(a.restore, map_location=dev, weights_only=False)
        agent.actor.load_state_dict(c["actor_state_dict"])
        agent.qnet.load_state_dict(c["qnet_state_dict"])
        agent.qnet_target.load_state_dict(c["qnet_target_state_dict"])
        with torch.no_grad():
            agent.log_alpha.copy_(c["log_alpha"].to(dev))
        agent.obs_norm.load_state_dict(c["obs_normalizer_state"])
        agent.critic_obs_norm.load_state_dict(c["critic_obs_normalizer_state"])
    rb = d.ReplayBuffer(ne, hp["buffer_size"], env.num_obs, env.num_actions, env.num_privileged_obs, dev)
    learn_from = (a.warmup if a.restore else hp["learning_starts"])
    os.makedirs(os.path.join(a.output_dir, "models"), exist_ok=True)

    def save(step):
        pt = os.path.join(a.output_dir, "models", f"{step * ne}.pt")
        torch.save(agent.state(step), pt)
        d.export_actor(pt, a.output_dir, step * ne)

    obs, cobs = env.reset_with_critic_obs()
    t0, m, n_upd = time.time(), {}, 0
    save(start)
    for i in range(iters):
        step = start + i
        with torch.no_grad(), agent.amp():
            act = agent.actor.explore(agent.obs_norm(obs, update=False))
        nobs, rew, done, info = env.step(act.float())
        trunc, raw = info["time_outs"], info["observations"]["raw"]
        ncobs = info["observations"]["critic"]
        tn = torch.where(trunc[:, None] > 0, raw["obs"], nobs)
        tc = torch.where(trunc[:, None] > 0, raw["critic_obs"], ncobs)
        rb.extend(obs, cobs, act.float(), rew.float(), tn, tc, done.long(), trunc.long())
        obs, cobs = nobs, ncobs
        if i > learn_from:
            m = agent.updates(rb, ne, i)
            n_upd += hp["num_updates"]
        if i % 200 == 0:
            print(f"it {step} alpha {agent.log_alpha.exp().item():.2e} train_rew {rew.float().mean().item():.4f} "
                  + " ".join(f"{k} {v.item():.4f}" for k, v in m.items()), flush=True)
        done_step = step + 1
        if (done_step - start) % every == 0 or done_step == start + iters:
            save(done_step)
    return dict(vector_steps=start + iters, start_step=start * ne, num_envs=ne, gradient_updates=n_upd, hyperparameters=hp,
                env_steps_per_s=iters * ne / (time.time() - t0))


def main():
    a = parse()
    if not a.inside:  # Playground venv: hand over to FastTD3's venv
        root = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
        py = os.environ.get("FASTTD3_PY", os.path.join(root, "fasttd3", ".venv", "bin", "python"))
        os.environ.setdefault("FASTTD3_SRC", os.path.join(root, "fasttd3", "fast_td3"))
        os.execv(py, [py, os.path.abspath(__file__), "--inside"] + sys.argv[1:])
    os.makedirs(a.output_dir, exist_ok=True)
    over = json.loads(os.environ.get("ALT_OVERRIDES_JSON", "{}"))
    meta = {"learner": a.learner, "num_timesteps": a.num_timesteps, "seed": a.seed, "clips": os.environ.get("CURATION_CLIPS"),
            "restore": os.path.basename(a.restore) if a.restore else None, "alt_overrides": over, "warmup": a.warmup}
    if os.environ.get("TRACKING_OVERRIDES"):
        meta["tracking_overrides"] = json.loads(os.environ["TRACKING_OVERRIDES"])
    f = os.path.join(a.output_dir, "learner.json")
    json.dump(meta, open(f, "w"), indent=1)
    t0 = time.time()
    meta.update((fasttd3 if a.learner == "fasttd3" else fastsac)(a, over))
    meta["wall_clock_s"] = time.time() - t0
    json.dump(meta, open(f, "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
