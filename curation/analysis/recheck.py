"""Audit re-checks that need no training (PREREG v3 amendment 2026-11-29b), from evaluation files already on disk.

1. Seed noise. Phase 1 ran every condition at seeds 0-2. The spread of a condition's mean e across seeds, pooled over
   conditions, estimates sigma_seed; a difference of two single-seed runs carries 2 sigma_seed^2 of variance on top of
   the clip-bootstrap variance. Every single-seed follow-up is restated with both, at 95% and at the
   study's 97.5% (the verdict uses 97.5%; corrected 2026-11-29c, it used 95%), with a fall-count bootstrap:
   "below bar" (upper < HARM), "at or above bar" (lower >= HARM) or "inconclusive".
2. Base components. e sees only joint angles (keypoints are base-frame FK), so each follow-up also reports the change
   in falls, body velocity error, yaw-rate error, height error, tilt and drift, from the same files.
3. Monotone selection score. score_v3 can exceed the per-frame fall cost (E_FAIL = 3), so a clip that falls at once can
   rank above one tracked to the end. score_v3 capped at E_FAIL (clip level) is monotone in falling. Phase 1's
   curated and curatedtn subsets are rebuilt with it and compared with the ones trained.

  python3 curation/analysis/recheck.py --out results/cv9/recheck.json
"""

import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "study"))
R = os.path.join(HERE, "..", "..", "results", "cv9")
HARM, E_FAIL, Z95, Z975 = 0.10, 3.0, 1.959964, 2.241403  # Z975: the study's own 97.5% level
PHASE1 = ("full", "curated_f55", "curatedtn_f55", "kinematic_f55", "random_f55")
FINAL = 201850880  # Phase 1 final checkpoint step (val_ckpts/<cond>_s<k>_<step>.json)
COMPONENTS = ("falls", "lin_vel", "yaw_rate", "height_err", "tilt_err", "pos_err", "yaw_err", "legs_rms", "keypoints")
# single-seed follow-ups: (name, split, bad-library file, reference file), all relative to results/cv9
FOLLOWUPS = [
    ("dose 23% broken", "val", "dose/val_cv9_full_s0.json", "dose/val_cv9_dose_clean_s0.json"),
    ("harm 50% broken", "val", "followup/val/full_c50_s0.json", "dose/val_cv9_dose_clean_s0.json"),
    ("harm 75% broken", "val", "followup/val/full_c75_s0.json", "dose/val_cv9_dose_clean_s0.json"),
    ("budget 25M, 75%", "val", "followup/val/c75_b25m_full_s0.json", "followup/val/c75_b25m_clean_s0.json"),
    ("budget 50M, 75%", "val", "followup/val/c75_b50m_full_s0.json", "followup/val/c75_b50m_clean_s0.json"),
    ("systematic", "val", "followup/val/v9s_full_s0.json", "followup/val/v9s_clean_s0.json"),
    ("signal", "val", "followup/val/v9v_full_s0.json", "dose/val_cv9_dose_clean_s0.json"),
    ("knee (78 vs 84 clean)", "val", "followup/val/knee78_s0.json", "dose/val_cv9_dose_clean_s0.json"),
    ("alias v9a", "val", "followup/val/v9a_full_s0.json", "dose/val_cv9_dose_clean_s0.json"),
    ("alias v9a", "test", "followup/test/v9a_full_s0.json", "followup/test/knee84_s0.json"),
    ("aliascur: curatedtn - random", "test", "followup/test/v9a_tn50_s0.json", "followup/test/v9a_rand50_s0.json"),
]


def clips(path):
    return json.load(open(os.path.join(R, path)))["clips"]


def seed_sd(split):
    """Pooled SD of a condition's mean e across seeds 0-2 (Phase 1), and its degrees of freedom."""
    ss, df, per = 0.0, 0, {}
    for c in PHASE1:
        if split == "val":
            f = [f"val_ckpts/{c}_s{k}_{FINAL}.json" for k in range(3)]
        else:
            f = [f"test/{c}_s{k}_nominal.json" for k in range(3)]
        if not all(os.path.exists(os.path.join(R, x)) for x in f):
            continue
        cl = [clips(x) for x in f]
        ids = sorted(set.intersection(*(set(x) for x in cl)))
        m = np.array([np.mean([x[i]["score"] for i in ids]) for x in cl])
        per[c] = [round(float(v), 4) for v in m]
        ss += float(np.sum((m - m.mean()) ** 2))
        df += len(m) - 1
    return (ss / df) ** 0.5, df, per


def restate(sd):
    out = []
    for name, split, bad, ref in FOLLOWUPS:
        a, b = clips(bad), clips(ref)
        ids = sorted(set(a) & set(b))
        d = np.array([a[i]["score"] - b[i]["score"] for i in ids])
        se_clip = d.std(ddof=1) / len(d) ** 0.5
        se = (se_clip ** 2 + 2 * sd[split] ** 2) ** 0.5
        lo, hi = d.mean() - Z95 * se, d.mean() + Z95 * se
        lo9, hi9 = d.mean() - Z975 * se, d.mean() + Z975 * se
        f = np.array([a[i]["falls"] - b[i]["falls"] for i in ids])
        fb = f[np.random.default_rng(0).integers(0, len(f), (10_000, len(f)))].sum(1)
        verdict = "below bar" if hi9 < HARM else "at or above bar" if lo9 >= HARM else "inconclusive"
        comp = {}
        for k in COMPONENTS:
            x = [a[i][k] - b[i][k] for i in ids if np.isfinite(a[i].get(k, np.nan)) and np.isfinite(b[i].get(k, np.nan))]
            comp[k] = round(float(np.sum(x) if k == "falls" else np.mean(x)), 5)
        out.append(dict(test=name, split=split, clips=len(ids), diff=round(float(d.mean()), 4),
                        se_clip=round(float(se_clip), 4), se_total=round(float(se), 4),
                        ci95=[round(float(lo), 4), round(float(hi), 4)],
                        ci97_5=[round(float(lo9), 4), round(float(hi9), 4)],
                        falls_ci97_5=[int(np.percentile(fb, 1.25)), int(np.percentile(fb, 98.75))],
                        # knee compares two clean sets and aliascur two selectors: not harm tests against HARM
                        verdict=None if name.startswith(("aliascur", "knee")) else verdict, components=comp))
    return out


def rerank():
    """Phase 1 curated / curatedtn subsets rebuilt with score_v3 capped at E_FAIL; compared with the trained ones."""
    os.environ.setdefault("OPENDUCK_ROOT", os.path.join(HERE, "..", "..", ".."))  # run_study reads it at import
    from run_curve import with_coverage
    man = json.load(open(os.path.join(R, "..", "..", "data", "clips_v9", "manifest.json")))
    cat = {c["id"]: c["category"] for c in man["clips"]}
    judged = {c["category"] for c in man["clips"] if c["split"] in ("val", "test")}
    per = [clips(f"scores_train_s{k}.json") for k in range(3)]
    tid = sorted(per[0])
    over = {k: sorted(i for i in tid if per[k][i]["score_v3"] > E_FAIL and per[k][i]["falls"] == 0) for k in range(3)}
    cap = lambda x: min(x, E_FAIL)  # noqa: E731
    ens = {i: float(np.mean([cap(p[i]["score_v3"]) for p in per])) for i in tid}
    vv = [clips(f"score_candidates/scores_val_s{k}_final.json") for k in range(3)]
    vids = sorted(vv[0])
    tn = {}
    for i in tid:
        vals = []
        for p, v in zip(per, vv):
            med = float(np.median([cap(v[j]["score_v3"]) for j in vids if cat[j] == cat[i]]))
            vals.append(cap(p[i]["score_v3"]) / med)
        tn[i] = float(np.mean(vals))
    res = {"never_falling_clips_over_E_FAIL": {f"s{k}": v for k, v in over.items()}}
    for name, score in (("curated", ens), ("curatedtn", tn)):
        for f in (55, 65, 75, 85):
            path = os.path.join(R, "subsets", f"{name}_f{f}.json")
            if not os.path.exists(path):
                continue
            old = set(json.load(open(path)))
            new = set(with_coverage(sorted(tid, key=lambda i: (score[i], i)), int(round(f / 100 * len(tid))), cat, judged))
            res[f"{name}_f{f}"] = {"clips": len(old), "changed": len(old ^ new) // 2,
                                   "dropped": sorted(old - new), "added": sorted(new - old)}
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=os.path.join(R, "recheck.json"))
    a = p.parse_args()
    sd, info = {}, {}
    for split in ("val", "test"):
        s, df, per = seed_sd(split)
        sd[split] = s
        info[split] = {"sigma_seed": round(s, 4), "df": df, "condition_means_by_seed": per,
                       "single_seed_difference_sd": round(s * 2 ** 0.5, 4)}
    res = {"harm_bar": HARM, "seed_noise": info, "followups": restate(sd), "monotone_rerank": rerank()}
    json.dump(res, open(a.out, "w"), indent=1)
    print(f"seed noise: val sigma {sd['val']:.4f} (single-seed diff sd {sd['val'] * 2 ** 0.5:.4f}), "
          f"test sigma {sd['test']:.4f}")
    print(f"{'test':32s} {'split':5s} {'diff':>7s} {'97.5% CI (clip + seed)':>22s}  verdict       "
          f"d_falls d_linvel d_height d_tilt")
    for r in res["followups"]:
        c = r["components"]
        print(f"{r['test']:32s} {r['split']:5s} {r['diff']:+7.3f} [{r['ci97_5'][0]:+.3f}, {r['ci97_5'][1]:+.3f}]  "
              f"{str(r['verdict']):13s} {c['falls']:+5.0f} {c['lin_vel']:+8.4f} {c['height_err']:+8.4f} {c['tilt_err']:+7.4f}")
    mr = res["monotone_rerank"]
    print("never-falling train clips with score_v3 > E_FAIL:", {k: len(v) for k, v in mr["never_falling_clips_over_E_FAIL"].items()})
    for k, v in mr.items():
        if k.startswith("curated"):
            print(f"  {k}: {v['changed']} of {v['clips']} clips change with the capped score")


if __name__ == "__main__":
    main()
