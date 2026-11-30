"""clips_x1 (docs/EXPLORATION.md, X1): good clips, and impossible ones of three kinds at three levels, from two sources.

Unavoidable error U (rad) of a clip: the smallest joint error any controller must make at some moment, because a target
is outside the joint's command range or moves faster than the env lets a joint target move (V_MAX). Per joint,
  range  max over frames of the distance outside the range
  speed  max over frames i < j of (|q_i - q_j| - V_MAX * (j - i) / FPS) / 2   (a command cannot cover the rest)
and U is the largest over both and over the joints. Balance, strength and grip are not in it. Possible: U <= 0.02;
borderline: up to 0.10; impossible: above. The good set and the exam keep clips with U <= 0.10.

Impossible kinds: fast (speed part = level, range part ~ 0), big (range part = level, speed part below it), both (each =
level); levels 0.1, 0.2, 0.4 rad; 18 clips per kind and level and source:
  versions   good train clips, time-compressed and / or with their joint excursion from home scaled up
  different  movement families that are not in the good set (FAMILIES), in joint space with a support sole held flat on
             the floor, raised by their frequency and / or size
Keypoint set v2. Writes the arms' train lists (A.json, V.json, D.json), eval.json and groups.json.

  cd Open_Duck_Playground && .venv/bin/python ../open-duck-curation/curation/clips/make_explore.py \
      --lib ../open-duck-curation/data/clips_v10x --out ../open-duck-curation/data/clips_x1
"""
import argparse
import collections
import json
import os
import sys

import mujoco
import numpy as np

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_library as ml  # noqa: E402
from make_infeasible import arrays  # noqa: E402

V_MAX = 5.24  # rad/s: the env's joint-target rate limit
KINDS, LEVELS, PER_CELL = ("fast", "big", "both"), (0.1, 0.2, 0.4), 18
MIN_FRAMES = 25  # a time-compressed version keeps at least half a second
TOL = 0.1  # a clip is kept if each part it should have is within 10% of its level
# joint-space families (14 joints: left leg, head, right leg), soles kept parallel in the sagittal plane; none is a good type
FAMILIES = {
    "deep_squat": {2: -1, 3: 2, 4: -1, 11: 1, 12: 2, 13: -1},
    "lunge": {2: -1, 4: 1, 11: -1, 13: -1},
    "high_knee": {2: -1, 3: 2, 4: -1},
    "straddle": {1: 1, 10: -1},
    "knees_in_out": {0: 1, 9: -1},
    "toe_rock": {4: 1, 13: 1},
}


def parts(q, lo, hi):
    """(range part, speed part) of the unavoidable error, rad."""
    rng = float(np.maximum(np.maximum(lo - q, q - hi), 0.0).max())
    s = 0.0
    span = float(np.ptp(q, axis=0).max())
    for k in range(1, len(q)):
        if V_MAX * k / ml.FPS >= span:  # no pair further apart can exceed what a command covers
            break
        s = max(s, float((np.abs(q[k:] - q[:-k]) - V_MAX * k / ml.FPS).max()) / 2)
    return rng, max(s, 0.0)


def bisect(f, lo, hi, target, it=40):
    """Smallest x in [lo, hi] with f(x) >= target (f increasing in the region used); None if f(hi) < target."""
    if f(hi) < target:
        return None
    for _ in range(it):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if f(mid) >= target else (mid, hi)
    return hi


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--lib", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--levels", type=float, nargs="+", default=list(LEVELS))
    p.add_argument("--per-cell", type=int, nargs=2, default=[PER_CELL, PER_CELL], metavar=("VERSIONS", "DIFFERENT"))
    p.add_argument("--min-versions", type=int, help="accept version cells with at least this many clips (default: full)")
    p.add_argument("--tries", type=int, default=400, help="draws per cell of different motions")
    p.add_argument("--version", default="x1")
    a = p.parse_args()
    m, d = ml.load_model()
    qadr = np.array([m.jnt_qposadr[m.actuator_trnid[i, 0]] for i in range(m.nu)])
    lo, hi = m.actuator_ctrlrange[:, 0].copy(), m.actuator_ctrlrange[:, 1].copy()
    home = m.keyframe("home").ctrl.copy()
    lib = np.load(os.path.join(a.lib, "library.npz"))
    man = json.load(open(os.path.join(a.lib, "manifest.json")))
    T = lib["q"].shape[1]
    rows, clips = {k: [] for k in lib.files}, []

    def add(c, arr, n):
        arr = dict(arr, keypts=ml.keypoints(m, d, qadr, arr["q"], "v2"))
        for k in lib.files:
            if k == "length":
                rows[k].append(np.int32(n))
                continue
            x = np.zeros((T,) + arr[k].shape[1:], dtype=lib[k].dtype)
            x[:n], x[n:] = arr[k], arr[k][-1]
            rows[k].append(x)
        r, s = parts(arr["q"], lo, hi)
        assert np.isfinite(arr["q"]).all() and np.isfinite(arr["base_pos"]).all() and np.isfinite(arr["lin_vel"]).all(), c["id"]
        clips.append(dict(c, index=len(clips), length=int(n), u_range=round(r, 4), u_speed=round(s, 4), u=round(max(r, s), 4)))

    # ---- good clips
    good = [c for c in man["clips"] if not c.get("contaminant")]
    dropped = collections.Counter()
    U = {}
    for c in good:
        i, n = c["index"], c["length"]
        U[c["id"]] = max(parts(lib["q"][i, :n].astype(float), lo, hi))
        if U[c["id"]] > 0.10:
            dropped[c["split"]] += 1
            continue
        add(c, {k: lib[k][i, :n] for k in lib.files if k not in ("length", "keypts")}, n)
    u = np.array(list(U.values()))
    print(f"good clips: possible (U <= 0.02) {(u <= 0.02).sum()}, borderline {((u > 0.02) & (u <= 0.10)).sum()}, above 0.10 "
          f"{(u > 0.10).sum()} of {len(u)}; dropped {dict(dropped)}")
    train = [c for c in clips if c["split"] == "train"]
    idx = {c["id"]: c["index"] for c in good}

    # ---- versions of the good train clips
    def version(c, s, g):
        i, n = idx[c["id"]], c["length"]
        N = int((n - 1) / s) + 1
        q = ml.resample(lib["q"][i, :n].astype(float), s, N)
        pos = ml.resample(lib["base_pos"][i, :n].astype(float), s, N)
        quat = ml.resample(lib["base_quat"][i, :n].astype(float), s, N)
        con = (ml.resample(lib["contacts"][i, :n].astype(float), s, N) > 0.5).astype(np.float32)
        quat /= np.linalg.norm(quat, axis=1, keepdims=True)
        q = home + g * (q - home)
        pos[:, :2] = pos[0, :2] + g * (pos[:, :2] - pos[0, :2])
        return q, pos, quat, con, N

    def make_version(c, kind, lv):
        spd = lambda s, g: parts(version(c, s, g)[0], lo, hi)[1]  # noqa: E731
        rgn = lambda g: parts(version(c, 1.0, g)[0], lo, hi)[0]  # noqa: E731
        g = (max(1.0, 0.98 * (bisect(rgn, 1.0, 12.0, 0.005) or 1.0)) if kind == "fast" else bisect(rgn, 1.0, 12.0, lv))
        if g is None:
            return None
        s = 1.0
        if kind != "big":  # resampling makes the speed part rise unevenly with s: first grid point within TOL of the level
            s = next((x for x in np.arange(1.0, 8.01, 0.05) if abs(spd(x, g) - lv) <= TOL * lv), None)
            if s is None:
                return None
        q, pos, quat, con, N = version(c, s, g)
        if N < MIN_FRAMES:
            return None
        pos[:, 2] = ml.grounded_height(m, d, qadr, q, quat, con)
        return dict(q=q, pos=pos, quat=quat, con=con, n=N, prm={"speed_factor": round(s, 3), "size_factor": round(g, 3)})

    # ---- different motions
    def pose_base(q, foot):
        """Base pose that keeps the support sole where it is at home (position and orientation), and both feet's heights."""
        site = [m.site("left_foot").id, m.site("right_foot").id]
        d.qpos[:] = m.keyframe("home").qpos
        mujoco.mj_kinematics(m, d)
        p0, R0 = d.site_xpos[site[foot]].copy(), d.site_xmat[site[foot]].reshape(3, 3).copy()
        z0 = [d.site_xpos[s][2] for s in site]
        pos, quat, con = np.zeros((len(q), 3)), np.zeros((len(q), 4)), np.zeros((len(q), 2), np.float32)
        for k, x in enumerate(q):
            d.qpos[:] = m.keyframe("home").qpos
            d.qpos[0:3], d.qpos[3:7] = 0, [1, 0, 0, 0]
            d.qpos[qadr] = x
            mujoco.mj_kinematics(m, d)
            Rf, pf = d.site_xmat[site[foot]].reshape(3, 3).copy(), d.site_xpos[site[foot]].copy()
            R = R0 @ Rf.T
            pos[k] = p0 - R @ pf
            mujoco.mju_mat2Quat(quat[k], R.flatten())
            other = pos[k] + R @ d.site_xpos[site[1 - foot]]
            con[k, foot], con[k, 1 - foot] = 1.0, float(other[2] - z0[1 - foot] < 0.004)
        for k in range(1, len(q)):
            if quat[k] @ quat[k - 1] < 0:
                quat[k] *= -1
        return pos, quat, con

    t = np.arange(T) / ml.FPS
    env_ = np.clip(np.minimum(t, t[-1] - t) / 0.4, 0, 1)
    env_ = env_ ** 3 * (10 - 15 * env_ + 6 * env_ ** 2)

    def different(fam, size, f, rnd):
        s = 0.5 * (1 - np.cos(2 * np.pi * f * t)) if fam in ("deep_squat", "high_knee") else np.sin(2 * np.pi * f * t)
        q = np.tile(home, (T, 1))
        for j, w in FAMILIES[fam].items():
            q[:, j] += size * w * env_ * s
        for j, (amp, fr, ph) in zip((5, 6, 7, 8), rnd["head"]):  # gentle head motion, well inside its limits
            q[:, j] += amp * env_ * np.sin(2 * np.pi * fr * t + ph)
        return q

    def make_different(fam, kind, lv, rnd):
        spd = lambda z, f: parts(different(fam, z, f, rnd), lo, hi)[1]  # noqa: E731
        rgn = lambda z: parts(different(fam, z, rnd["f"], rnd), lo, hi)[0]  # noqa: E731
        edge = bisect(rgn, 0.0, 4.0, 1e-4)
        z = 0.8 * edge if kind == "fast" else bisect(rgn, 0.0, 4.0, lv)
        if z is None:
            return None
        f = rnd["f"] if kind == "big" else bisect(lambda x: spd(z, x), rnd["f"], 8.0, lv)
        if f is None:
            return None
        q = different(fam, z, f, rnd)
        pos, quat, con = pose_base(q, rnd["foot"])
        return dict(q=q, pos=pos, quat=quat, con=con, n=T, prm={"family": fam, "size": round(z, 3), "freq_hz": round(f, 3), **rnd})

    def ok(x, kind, lv):
        r, s = parts(x["q"], lo, hi)
        near = lambda v: abs(v - lv) <= TOL * lv  # noqa: E731
        return (near(s) and r <= 0.02) if kind == "fast" else (near(r) and s < lv) if kind == "big" else (near(r) and near(s))

    groups = {"good": [c["id"] for c in train]}
    for src in ("versions", "different"):
        rng = np.random.default_rng(0 if src == "versions" else 1)
        used = collections.Counter()
        for kind in KINDS:
            for lv in a.levels:
                got = []
                want = a.per_cell[src == "different"]
                if src == "versions":
                    order = sorted(train, key=lambda c: (used[c["id"]], rng.random()))
                    cnt, made, skipped = collections.Counter(), {}, 0
                    for cap in (3, 99):  # at most 3 of a type per cell first; more of a type only to fill the cell
                        for c in order:
                            if len(got) == want or c["id"] in made or cnt[c["category"]] >= cap:
                                continue
                            x = make_version(c, kind, lv)
                            if not (x and ok(x, kind, lv)):
                                made[c["id"]] = None
                                skipped += 1
                                continue
                            made[c["id"]] = x
                            got.append((c, x))
                            cnt[c["category"]] += 1
                            used[c["id"]] += 1
                else:
                    tries = 0
                    while len(got) < want and tries < a.tries:
                        fam = list(FAMILIES)[tries % len(FAMILIES)]
                        tries += 1
                        rnd = dict(f=round(float(rng.uniform(0.3, 0.6)), 3), foot=int(rng.integers(2)),
                                   head=[[round(float(v), 3) for v in (rng.uniform(0.02, 0.15), rng.uniform(0.2, 0.6), rng.uniform(0, 6.28))]
                                         for _ in range(4)])
                        x = make_different(fam, kind, lv, rnd)
                        if x and ok(x, kind, lv):
                            got.append((dict(category=fam), x))
                g = f"{src}_{kind}_{lv}"
                need = want if src == "different" or a.min_versions is None else a.min_versions
                assert len(got) >= need, f"{g}: only {len(got)} of {want} clips"
                groups[g] = []
                for k, (c, x) in enumerate(got):
                    cid = f"{c.get('id', c['category'])}__{src[:3]}_{kind}_{lv}" + ("" if src == "versions" else f"_{k}")
                    e = dict(id=cid, category=c["category"], source=c.get("source", cid), split="train", params=x["prm"], generator=src,
                             kind=kind, level=lv, **({"derived_from": c["id"]} if src == "versions" else {}))
                    add(e, arrays(m, d, qadr, x["q"], x["pos"], x["quat"], x["con"]), x["n"])
                    groups[g].append(cid)
                print(f"{g:24s} {len(got):3d} clips  types {dict(collections.Counter(c['category'] for c, _ in got))}  median length "
                      f"{int(np.median([x['n'] for _, x in got])) if got else 0}")
    os.makedirs(a.out, exist_ok=True)
    np.savez_compressed(os.path.join(a.out, "library.npz"), **{k: np.stack(v) for k, v in rows.items()})
    json.dump(dict({k: v for k, v in man.items() if k not in ("clips", "extended_from")}, version=a.version, keypoint_set="v2",
                   edited_from=os.path.basename(os.path.normpath(a.lib)), clips=clips),
              open(os.path.join(a.out, "manifest.json"), "w"), indent=1, default=float)
    ids = {"A": groups["good"]}
    ids["V"] = ids["A"] + [i for g, v in groups.items() if g.startswith("versions") for i in v]
    ids["D"] = ids["A"] + [i for g, v in groups.items() if g.startswith("different") for i in v]
    ids["eval"] = [c["id"] for c in clips if c["split"] != "train"]
    for k, v in ids.items():
        json.dump(v, open(os.path.join(a.out, f"{k}.json"), "w"), indent=1)
    json.dump(dict(groups, impossible_versions=ids["V"][len(ids["A"]):], impossible_different=ids["D"][len(ids["A"]):]),
              open(os.path.join(a.out, "groups.json"), "w"), indent=1)
    assert len({c["id"] for c in clips}) == len(clips)
    print({k: len(v) for k, v in ids.items()}, "library", len(clips), "clips")


if __name__ == "__main__":
    main()
