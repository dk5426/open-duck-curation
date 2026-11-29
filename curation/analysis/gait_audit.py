"""Gait audit: do walking clips move the legs the way the real robot walks?

Three sources, the same measures for each:
  --robot DIR        robot walk logs (robot_logs/*walk.npz): the walker's joint targets, frames with a non-zero command
  --recordings DIR   raw Placo generator recordings (*.json), converted with make_library.gait_clip
  --lib DIR          a clip library (gait types and march leg lifts only)
Measures (both legs pooled): knee p1 / p50 / p99, hip-pitch and ankle p50, the fraction of frames with a knee under
0.5 rad (near straight), knee-branch flips (the knee crossing 0), the 99th-percentile knee speed (a robust peak) and
the step period (from the contact pattern). Clips (not robot logs) also get dynamic_check.check: servo lag and the ZMP
margin, plus the median ZMP margin and the fraction of frames outside the support, since the minimum alone can come
from a single edge frame.

  cd Open_Duck_Playground && .venv/bin/python ../open-duck-curation/curation/analysis/gait_audit.py \
      --robot ../robot_logs --recordings ../Open_Duck_reference_motion_generator/recordings \
      --lib ../open-duck-curation/data/clips_v9x --out audit.json
"""

import argparse
import glob
import itertools
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(HERE, "..", "clips"))
GAIT_CATS = ("walk_fwd", "walk_back", "side_step", "turn_in_place", "walk_turn", "march", "leg_lift")
LEG = {"knee": (3, 12), "hip_pitch": (2, 11), "ankle": (4, 13)}  # 14-joint order (left leg, head, right leg)
FPS = 50


def joint_stats(q):
    """Pooled left / right leg statistics. The right hip pitch is mirrored (its sign is opposite on the robot)."""
    k = np.concatenate([q[:, 3], q[:, 12]])
    hp = np.concatenate([q[:, 2], -q[:, 11]])
    an = np.concatenate([q[:, 4], q[:, 13]])
    kd = np.abs(np.gradient(q[:, [3, 12]], 1 / FPS, axis=0))
    flips = int(sum(np.sum(np.diff(np.sign(q[:, j])) != 0) for j in (3, 12)))
    return {"knee_p1": float(np.percentile(k, 1)), "knee_p50": float(np.median(k)), "knee_p99": float(np.percentile(k, 99)),
            "hip_pitch_p50": float(np.median(hp)), "ankle_p50": float(np.median(an)),
            "knee_straight_frac": float(np.mean(k < 0.5)), "knee_flips": flips,
            "knee_speed_p99": float(np.percentile(kd, 99))}


def step_period(con):
    """Mean time between successive touchdowns of the same foot (s), or None."""
    per = []
    for f in range(2):
        td = np.flatnonzero(np.diff(con[:, f].astype(int)) == 1)
        if len(td) > 1:
            per.append(np.mean(np.diff(td)) / FPS)
    return float(np.mean(per)) if per else None


def zmp_series(m, d, qadr, q, pos, quat, con):
    """ZMP signed margin per frame (m), the same model as dynamic_check.check."""
    import mujoco
    from scipy.signal import savgol_filter
    import dynamic_check as dc
    T = len(q)
    home = m.keyframe("home").qpos
    sole = [m.geom(n).id for n in dc.SOLE_GEOMS]
    corners = [m.geom_aabb[g, :3] + np.array(list(itertools.product((-1, 1), repeat=3))) * m.geom_aabb[g, 3:] for g in sole]
    com, sup = np.zeros((T, 3)), []
    for k in range(T):
        d.qpos[:] = home
        d.qpos[0:3], d.qpos[3:7], d.qpos[qadr] = pos[k], quat[k], q[k]
        mujoco.mj_kinematics(m, d)
        mujoco.mj_comPos(m, d)
        com[k] = d.subtree_com[m.body("base").id]
        pts = []
        for leg, g in enumerate(sole):
            if con[k, leg] > 0.5:
                w = corners[leg] @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g]
                w = w[np.argsort(w[:, 2])[:4]]
                pts.append(w[w[:, 2] <= w[0, 2] + 0.008, :2])
        sup.append(np.concatenate(pts) if pts else None)
    acc = savgol_filter(com, 9, 3, deriv=2, delta=1 / FPS, axis=0)
    margin = np.full(T, np.nan)
    for k in range(T):
        if sup[k] is not None:
            zmp = com[k, :2] - com[k, 2] / max(dc.G + acc[k, 2], 1e-3) * acc[k, :2]
            margin[k] = dc.signed_dist(zmp, sup[k])
    return margin


def clip_report(m, d, qadr, q, pos, quat, con):
    import dynamic_check as dc
    r = joint_stats(q)
    r["step_period_s"] = step_period(con)
    dyn = dc.check(m, d, qadr, q, pos, quat, con)
    mg = zmp_series(m, d, qadr, q, pos, quat, con)
    r.update(rate_lag_rad=dyn["rate_lag_rad"], zmp_min_mm=dyn["zmp_min_margin_mm"], zmp_out=dyn["zmp_out"],
             zmp_p50_mm=float(1000 * np.nanmedian(mg)), zmp_outside_frac=float(np.nanmean(mg < -0.005)),
             zmp_argmin_frame=int(np.nanargmin(mg)))
    return r


def robot(dir_):
    out = {}
    for f in sorted(glob.glob(os.path.join(dir_, "*walk*.npz"))):
        try:
            e = np.load(f, allow_pickle=True)
            tg, cm = e["targets"], e["commands"]
        except Exception:
            continue
        moving = np.abs(cm[:, :3]).max(axis=1) > 1e-3
        if moving.sum() < 100:
            continue
        r = joint_stats(tg[moving])
        r["frames"] = int(moving.sum())
        r["cmd_vx_max"], r["cmd_vy_max"], r["cmd_yaw_max"] = (float(np.abs(cm[moving, i]).max()) for i in range(3))
        out[os.path.basename(f)] = r
    return out


def summarise(rows, keys):
    rows = list(rows)
    s = {"n": len(rows)}
    for k in keys:
        v = np.array([r[k] for r in rows if r.get(k) is not None], dtype=float)
        if len(v):
            s[k] = [round(float(np.percentile(v, p)), 4) for p in (10, 50, 90)]
    return s


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--robot")
    p.add_argument("--recordings", nargs="*", default=[], help="one or more generator output folders")
    p.add_argument("--lib", nargs="*", default=[])
    p.add_argument("--out", required=True)
    a = p.parse_args()
    res = {}
    if a.robot:
        res["robot"] = robot(a.robot)
    if a.recordings or a.lib:
        import make_library as ml
        m, d = ml.load_model()
        qadr = np.array([m.jnt_qposadr[m.actuator_trnid[i, 0]] for i in range(m.nu)])
    for rd in a.recordings:
        rows = {}
        for f in sorted(glob.glob(os.path.join(rd, "*.json"))):
            try:
                rec = json.load(open(f))
                if "Frames" not in rec:
                    continue
                q, pos, quat, con, prm = ml.gait_clip(m, d, qadr, f, 1.0)
            except Exception as x:  # noqa: BLE001
                print("skip", f, x)
                continue
            r = clip_report(m, d, qadr, q, pos, quat, con)
            r["placo"] = {k: prm.get(k) for k in ("dx", "dy", "dtheta", "walk_com_height", "single_support_duration",
                                                  "walk_foot_height")}
            rows[os.path.basename(f)] = r
        res["rec:" + os.path.basename(os.path.normpath(rd))] = rows
    for ld in a.lib:
        lib = np.load(os.path.join(ld, "library.npz"))
        man = json.load(open(os.path.join(ld, "manifest.json")))
        rows = {}
        for c in man["clips"]:
            if c["category"] not in GAIT_CATS or c.get("generator") not in (None, "gait"):
                continue
            if c["category"] == "leg_lift" and not c["id"].startswith("march"):
                continue
            i, L = c["index"], c["length"]
            r = clip_report(m, d, qadr, lib["q"][i, :L], lib["base_pos"][i, :L], lib["base_quat"][i, :L], lib["contacts"][i, :L])
            r["split"], r["category"] = c["split"], c["category"]
            rows[c["id"]] = r
        res["lib:" + os.path.basename(os.path.normpath(ld))] = rows
    keys = ["knee_p1", "knee_p50", "knee_p99", "hip_pitch_p50", "ankle_p50", "knee_straight_frac", "knee_flips",
            "knee_speed_p99", "step_period_s", "rate_lag_rad", "zmp_min_mm", "zmp_p50_mm", "zmp_outside_frac"]
    summ = {src: summarise(rows.values(), keys) for src, rows in res.items()}
    json.dump({"summary": summ, "rows": res}, open(a.out, "w"), indent=1)
    for src, s in summ.items():
        print(f"== {src}  (n={s['n']}; p10 / p50 / p90 over clips)")
        for k in keys:
            if k in s:
                print(f"   {k:20s} {s[k]}")


if __name__ == "__main__":
    main()
