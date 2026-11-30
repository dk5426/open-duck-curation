# Pre-registration v3: trackability curation on a realistically messy library (v9)

Status: written 2026-11-19 by Dhawal Kabra after the cv7 study (PREREG v2) and before any v9 training, including the
dose check. The owner approved writing, committing and proceeding; team signatures follow during the dose check.
Changes after this commit go to "Amendments" with a date and a reason.

**What is new, and why.** cv7 (PREREG v2) failed its primary test: plain curation lost to full at 55% because the
tracking score mixes how hard a motion type is with whether a clip is broken, so curation dropped hard clean gaits.
Two fixes found after cv7, so exploratory there, tied the oracle: stratified curation and **type-normalised curation**
(`curatedtn`, each clip's score divided by the median score of clean val clips of its own type; exploratory cv7 result
−0.032 vs full, CI [−0.099, −0.005]). v9 tests type-normalised curation **confirmatorily** on a new library that looks
more like real data: more motion types, few broken clips, broken clips inside real types, more kinds of breakage.
Everything from cv7, cv8 (cancelled) and before is exploratory and is not re-used as evidence.

## 1. Data: `data/clips_v9` (`curation/clips/make_v9.py`, frozen at the commit that records its counts below)

- **14 motion types:** walk_fwd, walk_back, side_step, turn_in_place, walk_turn, leg_lift (march, stomp, kick, tap),
  crouch, bow, sway, head, hop, dance, headbang, twist.
- **Clean clips per type:** 6 train, 3 val, 5 test, split by source; val and test sources never appear in train; test
  parameters mostly inside the train range.
- **Broken train clips, 20-25% of train,** each a broken copy of a clean train source of the same type. Labels are known
  by construction, and every "impossible" one is confirmed by a check:
  - impossible: balance shove (hold test fails), joint limit (kinematic check fails), hop take-off (take-off speed beyond
    the legs), speed (servo lag beyond the worst clean v7 walking gait), one foot held up too long (hold test with the
    raised foot fails);
  - corrupted (possible in principle, bad data): noise, glitch, foot skate.
- Counts, per-clip evidence and GIFs: `data/clips_v9/DATASET.md`, `results/clips_v9/gifs/` (filled in at the freeze
  commit, see Amendments).

## 2. Dose check (before the study; validation only)

- full vs clean-only (the clean train clips only), PPO 200M, seed 0, scored on the **val** clips (10 rollouts,
  original `score`); the test set is not touched.
- **Requirement:** val e(full) − val e(clean-only) ≥ 0.03. If not met, the breaks are made more severe (larger shoves,
  amplitudes, compression) and the check re-runs, at most 2 rounds, each recorded in Amendments before the next.
  If it still fails, the study runs anyway and is reported as "the contamination is tolerated".

## 3. Selection

- **Scoring policies:** three, seeds 0, 1, 2, PPO 300M on all train clips; every train clip scored with 10 rollouts.
- **Score:** `score_v3` (legs / 0.10 + keypoints / 0.02 + position / 0.05 + heading / 0.2 + tilt / 0.1, 3 per frame
  after a fall), fixed in advance from cv7; no label-based choice. AUC against the labels is reported, not used.
- **Selectors** (keep the top n = f × |train| with the cv7 coverage rule):
  - `curated`: ensemble score_v3, lowest first (ExBody2);
  - `curatedtn`: ensemble over scorers of score_v3(clip) / median score_v3 of the clean **val** clips of the clip's own
    type, each scorer's own evaluation; lowest first;
  - `kinematic`: kinematic check passes first (fixed random order), then by kinematic score;
  - `random`: one seeded draw per training seed;
  - `full`: everything. No oracle (owner's decision).
- **Keep-fractions:** 55, 65, 75, 85%. **Main fraction: 55%.**

## 4. Phase 1 (`run_curve.py --tag cv9`)

PPO with reference feed-forward, 200M steps, seeds 0-2, every selector × fraction, plus full. Test: nominal for every
run; pushes 0.3 / 0.6 m/s and friction × 0.6 at 55% and full; 10 rollouts per clip. Training cost as in PREREG v2.

## 5. Primary hypotheses and pass bar (main fraction, nominal test, original `score`)

- **H1:** `curatedtn` beats full and random.
- **H2:** `curated` beats full and random.
- **Pass for each:** both differences have the 97.5% source-level bootstrap CI entirely below 0 (Bonferroni over H1, H2),
  and no type's completion is more than 0.05 below full's. Robust pass: survives every single test-clip removal.
- **Test-clip rule:** a test clip is dropped from every comparison if every condition falls in at least half of its
  rollouts. Results are also reported without any type that is near failure for every condition (owner's decision:
  such types stay in training).

## 6. Secondary and exploratory

- Secondary (pre-registered, no bar, no correction): the curve; score_v2 / score_v3 / tilt; falls; pushes, friction;
  training cost; per-type results; per kind of break: the share each selector keeps, and AUC of the scores.
- Phases 2 and 3 below.

## 7. Phases 2 and 3 (after Phase 1)

- **f\*:** `curatedtn`'s keep-fraction with the lowest mean val e over the 3 seeds (final checkpoint, 10 rollouts,
  original score), **restricted to 55, 65, 75%**; 55% if within 0.01 of the best.
- **Phase 2:** PPO without feed-forward, SAC, ARS, DAgger, FastTD3 (the runner of commit ee1cc3a), equal wall-clock
  budget (the mean Phase 1 PPO run); conditions full, curated, curatedtn, kinematic, random at f*; 3 seeds. Accepted
  departures, reported as limitations: SAC's critic sees only the actor's observation; FastTD3 runs without
  torch.compile; the DAgger teacher's own training is not charged to its budget.
- **Phase 3 (PPO, 3 seeds),** each against full and curatedtn at f*: soft weighting, failure-prioritised sampling,
  curriculum, adaptive tracking tolerance, repair (impossible breaks replaced by their largest feasible version;
  corrupted ones filtered). Implementation details go into Amendments before Phase 3 runs.

## 8. Predictions (before any v9 result)

- **P1.** The dose check passes: full is worse than clean-only on val by ≥ 0.03.
- **P2.** H1 passes; H2 does not (plain curation still drops hard clean types).
- **P3.** curatedtn keeps a smaller share of impossible breaks than curated, and both keep corrupted breaks at higher
  rates than impossible ones.
- **P4.** Off-policy learners (SAC, FastTD3) show a larger full − curatedtn gap than PPO; PPO without feed-forward too.

## Sign-off

| Name | Date |
|---|---|
| Dhawal Kabra | 2026-11-19 (in chat) |
| Kanad Patel | 2026-11-24 (in person, recorded by Dhawal Kabra; covers amendments to 2026-11-23) |
| Neer Patel | 2026-11-24 (in person, recorded by Dhawal Kabra; covers amendments to 2026-11-23) |
| Pierrick Rugery | 2026-11-24 (in person, recorded by Dhawal Kabra; covers amendments to 2026-11-23) |

## Amendments
- 2026-11-20, data freeze before any v9 training: `data/clips_v9` at commit c2a07be (`docs/DATASET_V9.md`). 221
  clips: train 109 = 84 clean (6 per type) + 25 broken (22.9%; 16 impossible: 5 shove, 3 joint limit, 2 take-off,
  3 speed, 3 one foot long; 9 corrupted: 3 noise, 3 glitch, 3 foot skate), val 42 (3 per type), test 70 (5 per type).
  Departures from §1 recorded in DATASET_V9.md: gait shoves are 7 cm backwards (12 cm forward is out of the legs'
  reach), the speed bar is 0.698 rad (worst of 64 clean v7 gait clips), 9 clean gait sources that failed the kinematic
  check were swapped for spares. Clean-only for the dose check = the 84 train clips with `feasibility.corrupted` false.
  The dose check's full run is named cv9_full_s0 and is re-used as Phase 1's full seed 0 (same settings).
- 2026-11-21, f\* (§7) before any Phase 2 run: mean val e of curatedtn (final checkpoint, 10 rollouts, original
  score) 55% 0.386, 65% 0.366, 75% 0.370 -> **f\* = 65%** (`results/cv9/fstar.json`). The Phase 1 runner scored
  validation only at the main fraction, so these 9 evaluations were run separately on CPU. Phase 2 budget: the mean
  cv9 PPO run is 1.552 h (48 runs), within 0.6% of cv7's, so cv7's calibrated step counts are reused
  (`results/cv9/phase2_calibration.json`). Before Phase 2, a smoke run per learner (curatedtn, seed 0, short budgets) on
  v9 must produce a test evaluation. Phase 2 learners in order PPO without feed-forward, SAC, DAgger, ARS, FastTD3.
  `phase2_analysis.py` uses curatedtn as the reference condition when there is no oracle (P4: full − curatedtn gap vs
  PPO's).
- 2026-11-22, Phase 2 stopped and redesigned before any Phase 2 analysis (owner's decision). After 18 of 75 runs the
  comparison was not fair to the learners: only PPO had the reference feed-forward switched deliberately, brax SAC ran
  with the feed-forward (no override), a critic without the privileged state, 128 envs, batch 512 and an entropy
  weight starting at 1, and no learner but PPO had any tuning. PPO without feed-forward (e ≈ 1.55) and SAC (e ≈ 1.96)
  were far from PPO (0.37), so no curation effect could show. The 18 runs (`results/cv9/phase2/`) are reported as the
  stopped design, not as Phase 2 results. **Phase 2 v2:**
  - **One contract for every learner:** the Phase 1 env, reward, randomization, clip lists and feed-forward action
    (q_ref(t+1) + 0.25 a); actor sees `state`; every learner with a critic gets the privileged critic
    (`privileged_state`). PPO without feed-forward stays, reported as an action-space ablation, not as a learner.
  - **Learners:** PPO, FastTD3, FastSAC (Holosoma's implementation and its whole-body-tracking recipe, replacing brax
    SAC), ARS, DAgger. DAgger is reported as distillation of the same-condition PPO teacher (teacher cost excluded,
    as before); its ceiling is the teacher.
  - **Equal tuning budget:** every learner, PPO included, gets 4 configurations fixed in advance (its published
    defaults plus 3 variants, listed in `results/cv9/phase2v2/tuning.json` before the tuning runs), trained once on
    full, seed 0, at the budget; the configuration with the lowest val e (10 rollouts, original score) is used.
    PPO's Phase 1 configuration is one of its 4; if another wins, PPO's Phase 2 row is rerun with it.
  - **Budget:** equal wall-clock (1.552 h, as before); env steps and gradient updates are reported for every run.
    A learner that fails the gate gets one run at 4x the budget (full, seed 0) to show whether it is budget-bound.
  - **Competence gate (val, before any curation run):** val e(full) ≤ 2 × PPO's val e(full) and val fall rate ≤ 0.2.
    Learners that pass run full, curated, curatedtn, kinematic, random at f* = 65%, seeds 0-2; those that fail are
    reported as "not competent at this budget" with no curation runs.
  - **Analysis:** within-learner paired differences vs full with 97.5% source-level CIs, the Phase 1 drop rule, on
    the test set of the next item.
- 2026-11-22, measurement additions (owner's decision), applied to Phase 1's existing checkpoints and to every later
  run: (1) the test set grows to about 12 clean clips per type (`data/clips_v9x`, same rules as §1; train and val
  unchanged; the original 70 clips stay and are also reported alone, so the confirmatory H1 / H2 result on the 70
  clips is unchanged and the larger set is secondary); (2) `eval_clips.py` adds fall-free tracking error
  (`score_alive`), action rate, foot slip and base-height error, and a `--dr` evaluation under the training
  randomization; nominal and DR evaluations of every Phase 1 checkpoint on the larger test set are secondary results.
- 2026-11-23, contamination follow-up (owner's decision), written before any of its runs and after Phase 1 was seen on
  the same test clips, so it is a **follow-up, not confirmatory**; H1 / H2 and Phases 1-3 are unchanged. It starts after
  Phase 2 v2 finishes. **Question:** when broken clips measurably harm training, does curation recover the loss better
  than removing the same number of clips per type at random?
  - **Libraries:** the same 84 clean train clips, val clips and test clips (`clips_v9x`, 168), with broken clips at 0%,
    23% (v9's 25), 50% (84) and 75% (252) of train, made by the v9 break generator, balanced across types.
  - **Conditions:** clean-only, full, random, `curated`, `curatedtn`; PPO, Phase 1 base configuration, 200M steps, 3
    seeds. Random and both selectors keep the **same number of clips per type**. Scoring policies are retrained on each
    library (3 seeds, 300M steps).
  - **Harm check first:** full at 50% and 75%, seed 0, against clean-only on val (10 rollouts, original score). A level
    goes on only if val e(full) − val e(clean-only) ≥ 0.10; otherwise it is reported as tolerated. If no level passes,
    the follow-up stops.
  - **Keep-fraction:** at each level that passes, `curatedtn`'s fraction with the lowest val e over 25, 40, 55, 70, 85%
    (seed 0), used for every selector and for random. No label is used. The 0% level uses 65%.
  - **Recovery** = (e(full) − e(curated)) / (e(full) − e(clean-only)), on test.
  - **Curation helps only if all hold:** (1) harm as above; (2) the selector beats random with the 97.5% source-level
    CI below 0 on the 168 test clips, Phase 1 drop rule; (3) its absolute gain over full grows with contamination across
    the levels; (4) at 0% it is not worse than full (CI upper bound ≤ 0.03).
- 2026-11-25, harm check result and budget follow-up (owner's decision), written after the harm check and before any
  budget run. **Harm check:** val e(full) 0.348 at 50% and 0.341 at 75%, against clean-only's 0.361. Both levels are
  tolerated, so the 2026-11-23 follow-up stops as written (`results/cv9/followup/harm.json`). The 23% dose gap (0.043,
  seed 0) is within seed spread: full's final val e over seeds 0-2 is 0.404, 0.396 and 0.367. **Budget follow-up:**
  an untrackable clip can only cost samples, so harm may need a scarce budget. FastTD3, the only learner with a
  significant gain, trained for 54M env steps. Runs: PPO, Phase 1 base configuration, seed 0, on `clips_v9c75`; full
  (all 336 train clips) and clean-only (the 84 clean train clips, `results/cv9/dose/clean_only.json`); 25M and 50M env
  steps; val evaluation (10 rollouts, original score). The bar is the same: a budget goes on only if val e(full) −
  val e(clean-only) at that budget ≥ 0.10. A budget that passes gets the 2026-11-23 comparison (conditions, equal
  clips per type, keep-fraction rule, pass criteria (2) and (4)) at that budget and library, with scoring policies at
  300M steps, recorded in a further amendment before those runs. If neither budget passes, the follow-up ends:
  harm does not appear even with scarce samples.
- 2026-11-25, budget result and systematic-error follow-up (owner's decision), written after the budget runs and
  before the new library exists. **Budget result:** val e(full) − val e(clean-only) on `clips_v9c75` is +0.020 at 25M
  and −0.003 at 50M, so both are tolerated and the budget follow-up ends (`results/cv9/followup/budget_harm.json`).
  v9's breaks are local defects in copies whose clean source is also in training, so the policy always sees the right
  motion. **Systematic follow-up** (it tests what trackability curation can miss, not only whether it helps):
  - **Library `clips_v9s`:** the same val (42) and test (168) clips as `clips_v9x`. In train, 3 of the 6 clean sources
    of every type (fixed seeded draw) are **replaced** by a systematically wrong version, so no clean twin is left:
    42 clean + 42 wrong, no other broken clips. The errors are the kind retargeting makes. (a) **Joint offset:** a
    constant calibration offset of 0.10-0.15 rad on hip pitch, knee or ankle pitch, the same sign on both legs for the
    whole clip, with the root height re-solved so stance soles stay on the ground. (b) **Foot skate:** every stance
    foot slides 3-5 cm over each stance phase. Each type gets both kinds as evenly as 3 allows (21 + 21 overall).
    Every wrong clip must be **feasible**: it passes v9's kinematic, joint-limit and hold checks, so it is trackable
    and wrong. A clip that fails is re-drawn, and that is recorded.
  - **Harm check:** PPO, Phase 1 base configuration, 200M steps, seed 0: full (all 84) against clean-only (the 42 clean
    clips), val (10 rollouts, original score). It passes if val e(full) − val e(clean-only) ≥ 0.10. The v9 clean-only
    run (84 clips, 0.361) is reported alongside. If it fails, the follow-up ends: systematic errors are tolerated too.
  - **If it passes:** the 2026-11-23 comparison (conditions, equal clips per type, keep-fraction rule, pass criteria
    (2) and (4)) on `clips_v9s`, scoring policies at 300M, recorded in an amendment before those runs. We also report
    each selector's share of wrong clips kept, and the AUC of the scores against the labels.
  - **Prediction, before any run:** if harm appears, trackability scores separate the wrong clips poorly (AUC < 0.7),
    because they are trackable.
- 2026-11-25, systematic result and inconsistent-signal follow-up (owner's decision), written after the systematic run
  and before the new library exists. **Systematic result:** val e(full) 0.409 against clean-only (42 clips) 0.401, so
  it is tolerated and the systematic follow-up ends (`results/cv9/followup/systematic_harm.json`). Both are about 0.04
  above v9's 84-clip clean-only (0.361), so losing correct motions costs more than training on wrong ones. **Signal
  follow-up:** every earlier bad clip changed the motion that the policy sees in its reference. This test keeps each
  clip's joints and keypoints and makes the reference's summary signals, which the policy observes and is rewarded
  on (base linear velocity xy, yaw rate, base height), disagree with its own motion, as a wrong frame rate or ground
  height in retargeting would.
  - **Library `clips_v9v`:** val (42) and test (168) as `clips_v9x`. Train is the 84 clean clips plus one corrupted copy
    of each (84; 50%), identical joints, keypoints and contacts. Gaits: linear velocity ×0.5 or ×2 (alternating).
    Turning types: yaw rate ×0.5 or ×2, and linear velocity too where it is not zero. Standing types: base height
    +2 to +4 cm (positive only, so the reset cannot start inside the floor). The change is constant over the clip.
  - **Harm check:** PPO, Phase 1 base configuration, 200M steps, seed 0, full (168), against the dose check's clean-only
    run (the same 84 clean clips, same settings; val e 0.361). It passes if val e(full) − 0.361 ≥ 0.10.
  - **If it passes:** the 2026-11-23 comparison on `clips_v9v`, recorded in an amendment before those runs. **If it
    fails, the search for harmful clips ends** and the study is written up.
- 2026-11-25, signal result and backward-knee test (owner's decision), written after the signal run and before the
  knee run. **Signal result:** val e(full) 0.341 against clean-only's 0.361, so it is tolerated
  (`results/cv9/followup/signal_harm.json`). **Finding:** 30 of the 294 clips labelled clean in `clips_v9x` (6 train,
  6 val, 18 test; 25 of them gentle-style gaits) bend a knee past straight to the other side (knee < 0 rad, against
  about +1.3 standing) for at least 20 of their frames. This comes from the gait generator, not from v9's breaks, and
  the kinematic check passes them because the knee range is ±1.57 rad. Every test fall of every Phase 1 and Phase 2
  run is on these 18 test clips, and all 4 val clips that always fall are among the 6 val ones. **Knee test:** PPO,
  Phase 1 base configuration, 200M steps, seed 0, on the 78 clean train clips without the 6 backward-knee ones
  (`results/cv9/followup/knee_removed.json`), against the dose check's clean-only run (all 84). **Primary:** val e on
  the 36 val clips without the backward-knee ones. It passes if val e(84) − val e(78) ≥ 0.10, the bar of every
  earlier harm check. One seed cannot resolve differences below about 0.04, which is the seed spread of full on v9.
  **Secondary:** test e of both runs on the 150 test clips without the backward-knee ones, and on the 18 with them.
  Separately, results on the 150 clean test clips will be reported for Phases 1 and 2 as a secondary analysis.
- 2026-11-26, knee result and aliasing test (owner's decision), written after the knee run and before the aliased
  library or its run. **Knee result:** val e on the 36 val clips without backward-knee clips is 0.279 with all 84
  clean train clips and 0.286 without the 6 backward-knee ones, so harm is −0.007, tolerated
  (`results/cv9/followup/knee_harm.json`). On the 18 backward-knee test clips, training with them gives 0.719 and
  without them 0.907. **Why another test:** every bad clip so far changed a channel the policy observes (the reference
  joints, their preview, base velocity, yaw rate, height), so the policy could tell each one from its clean source and
  learn it separately. Harm needs the opposite: a clip identical to a clean one in every observed channel that rewards
  something else (aliasing). Four rewarded reference signals are never observed: keypoints, contacts, orientation,
  and the per-clip tolerances derived from them. **Library `clips_v9a`** (`make_v9.py --aliased`): the 84 clean
  train clips of `clips_v9x` plus one copy of each. Every array of a copy is bit for bit its clean clip's except:
  - both foot keypoints are shifted forward in the body frame by d, set per clip so that tracking the clean motion
    misses the copy's keypoint target by σ/√2 under the copy's own tolerance, where the Gaussian reward is steepest
    (d = 7 to 32 mm, median 13 mm);
  - the left and right contact labels are swapped.

  Orientation is left out, because the env also spawns the robot at the reference orientation, which would make a
  copy observable. Val and test are `clips_v9x`'s, all clean. **Run:** PPO, Phase 1 base configuration, 200M steps,
  seed 0, on all 168 train clips, against the dose check's clean-only run (84). **Primary:** val e on the 42 val
  clips. It passes if val e(v9a) − val e(clean-only) ≥ 0.10, the bar of every earlier harm check. **Prediction:** if
  the policy splits the difference between each clean clip and its copy, the feet shift about d/2 on clean clips.
  The keypoint term alone then adds about d/5 / 0.02 to e (+0.07 to +0.16), plus joint error, so a pass is
  plausible but not certain. **Secondary:** test e of both runs on the 168 test clips, and the keypoint and leg
  components of e on val and test. If it passes, a curation comparison on `clips_v9a` gets its own amendment first.
  If it is tolerated, we report that this policy tolerates even aliased defects at this size.
- 2026-11-27, alias result and curation on the aliased library (owner's decision), written after the alias run and
  before any scoring of `clips_v9a`'s train clips or any curation run. **Alias result:** val e 0.397 against
  clean-only's 0.361, so harm is +0.036, tolerated by the 0.10 bar (`results/cv9/followup/alias_harm.json`). It is
  the first systematic harm, though: keypoint error rises on 41 of the 42 val clips (2.00 → 2.76 mm) and on all 168
  test clips (1.83 → 2.67 mm), while joint error is unchanged. The keypoint term accounts for the whole rise in e
  (+0.038 val, +0.042 test). **Test:**
  - The alias run (all 168 train clips) scores every train clip (10 rollouts).
  - **Type-normalised curation** ranks clips by score_v3 divided by the median score_v3 of the scorer's own clean
    val clips of the same type (Phase 1's v9 definition, grouped by type) and keeps 84 of the 168 (50%, as many clips
    as there are clean ones).
  - **Random** draws 84 uniformly (seed 1000).
  - Both subsets use Phase 1's coverage rule, then train PPO on the Phase 1 base configuration for 200M steps, seed
    0, on GPUs 1 and 2, scored on val and on the 168 test clips.

  Plain (global-rank) curation is not run. Phase 1 showed it drops hard types first, and here the copies of the
  cheap static types score better than the clean gaits, so it would test type balance rather than the copies.
  **Primary:** test e on the 168 test clips. Curation helps if the 97.5% clip-bootstrap CI of mean(e(random) −
  e(curatedtn)) is above 0. **Secondary:** the same on val, the same for the keypoint component, the number of
  aliased copies each subset keeps, and both subsets against the two references already run, all 168 (the alias
  run) and the 84 clean ones (the dose check's clean-only run). **Prediction:** random keeps about 42 copies, and
  type-normalised curation keeps far fewer, because a copy and its clean twin act alike but the copy's keypoint
  targets are missed. If so, curation should recover most of the 0.8 mm keypoint rise and about 0.02 to 0.04 of e on
  test. One seed resolves about 0.02 on 168 test clips, so a real but small effect can still come out "no gain".
- 2026-11-29, curation result, new clean gaits and a dose ladder of aliased copies (owner's decision), written after
  the curation-on-v9a runs and before any v10 library or run. **Curation result:** test e 0.418 (curatedtn) against
  0.410 (random), difference −0.008, 97.5% CI [−0.049, +0.021], no gain (`results/cv9/followup/alias_curation.json`).
  Curatedtn kept 37 of the 84 copies and random kept 47. Both halves cover fewer distinct motions than the clean 84
  (curatedtn 47, random 68), so their gap to clean-only measures lost coverage rather than contamination.
  **Why the clean base is rebuilt.** An audit against the robot's walk logs (`curation/analysis/gait_audit.py`) shows
  that the v9x gait clips do not walk the way the robot walks. They were generated at walking height 0.220 m with
  0.30 / 0.40 s single support, which straightens the legs:

  | | robot logs (15 walks) | upstream recordings the robot's walker learned from (240) | v9x gait clips (115) |
  |---|---|---|---|
  | knee p50 (rad, median over clips) | 1.36 | 1.32 | 0.85 |
  | hip pitch p50 (rad) | −0.76 | −0.78 | −0.50 |
  | knee speed p99 (rad/s) | 5.9 | 14.9 | 8.5 |
  | step period (s) | – | 0.52 | 0.88 |

  The upstream recordings (0.205 m, 4 cm foot lift, 0.18 s) have the robot's posture, but their swing knee reaches
  1.92 rad, past the 1.66 rad limit, and their knee speed is 2.5x the robot's. Our ZMP check fails the upstream
  recordings on 42% of frames too (median margin −2.9 mm), so it is reported but not used as a gate for gaits.
  **Step 1, v10 gaits.** `make_v9.py --gait-set v10`: walking height 0.205 m (upstream), foot lift 2 cm, single support
  0.22 s ("normal") and 0.26 s ("gentle"); the same sources, splits, spares and clean checks as v9 / v9x; every
  non-gait clip is regenerated and must equal its v9x clip bit for bit. Libraries `clips_v10` and `clips_v10x`
  (`--extend-test`). Chosen from two pilots of six sources each (`diag`, not committed), before any v10 library.
  **Checks** on the v10x gait and march clips, all four required: (a) median over clips of knee p50 within 0.10 rad of
  the robot's 1.36; (b) every clip passes `check_clip` (knee inside 1.66); (c) no knee-branch flips; (d) median knee
  speed p99 at most 2x the robot's (11.8 rad/s). A failed check stops the amendment before any run.
  **Step 2, aliased copies at fixed coverage.** `clips_v10a{1,3,7}`: all 84 clean train clips of `clips_v10x` plus k
  copies of each (k = 1, 3, 7; a copy fraction p = k / (k + 1) = 0.50, 0.75, 0.875), val / test as `clips_v10x`. A
  copy equals its clean clip in every observed channel (joints, preview, velocities, base pose) and differs only in
  two rewarded, never observed arrays:
  - keypoints: the forward kinematics of the clip's own joints with both hip pitches rotated by θ (the whole leg
    swung forward, a self-consistent pose the robot can reach), θ set per clip so that tracking the clean motion
    misses the copy's keypoints by σ/√2 under the copy's own tolerance (where the Gaussian reward pulls hardest);
  - contacts: left and right labels swapped (as v9a).

  The k copies of a clip are identical, so k only sets how often the copy's reward is sampled. The smaller doses are
  the first rows of the larger ones. Orientation stays out: the env spawns the robot at the clip's orientation, which
  would make a copy observable. Keeping every clean clip removes the coverage loss, and because a copy shows exactly
  the clean clip's observations, the visited states are unchanged too. Only the reward on those states changes.
  **Runs:** PPO, Phase 1 base configuration, 200M steps, seed 0: v10 clean (the 84 clean train clips of `clips_v10x`)
  and full on each of `clips_v10a1`, `clips_v10a3`, `clips_v10a7`; GPUs 1 and 2 only, one run per GPU, scored on the
  42 val and 168 test clips (10 rollouts, original score). **Primary:** harm_k = val e(v10a_k) − val e(v10 clean).
  Harmful contamination is shown if harm_k ≥ 0.10 for any k, and the smallest such k is reported as the dose.
  **Secondary:** the same on test; the keypoint and leg components; falls; 97.5% clip-bootstrap CIs of the paired
  per-clip differences; v10 clean against v9x clean-only by type (descriptive, as the clips differ).
  **Prediction:** on an observation shared by a clean clip and its copies, the policy can only take one action, so it
  maximises (1 − p) R_clean + p R_copy. At the copy's miss σ/√2 the copy's Gaussian has zero curvature, so as p grows
  the clean clip's own reward is the only thing holding the policy back, and harm should grow faster than p. From
  v9a (p = 0.5, +0.036): k = 1 about +0.04, k = 3 about +0.08 to +0.15, k = 7 above +0.15. If even k = 7 is tolerated,
  we report that this policy tolerates aliased label errors at 7 to 1. A passing dose gets a curation comparison only
  in a later amendment.
- 2026-11-29b, method audit, no-training re-checks and pipeline v4 (owner's decision), written while the v10 dose
  ladder trains: the v10 clean and k = 1 evaluations exist but have not been opened, and the k = 3 and k = 7 runs are
  still training. **Audit.** The training, evaluation and curation code was specified line by line and compared with
  the published trackers and their code (DeepMimic, PHC, BeyondMimic / mjlab, PBHC, ASAP, GMT, ProtoMotions, ExBody2,
  Open Duck Playground), the curation literature (H2O, PHC, ExBody2, PBHC, PHUMA, EGM, GMT) and RL statistics
  standards (Henderson, Colas, Agarwal, Patterson). No bug touches a reported comparison: no test clip reaches
  training, and training and evaluation run the same env code. **Re-checks** (`curation/analysis/recheck.py`,
  `check_normaliser.py`; `results/cv9/recheck.json`):
  - Seed noise from Phase 1's three seeds per condition: σ_seed = 0.0139 on val e (a single-seed difference carries
    ±0.020) and 0.0069 on test. With it added to the clip bootstrap, every single-seed harm test keeps its verdict and
    every 95% upper bound is below 0.10 (largest: 23% broken, +0.043 [−0.008, +0.095]). The v9a alias harm on test is
    +0.040 [+0.019, +0.061]: real, and below the bar.
  - e is a function of joint angles only (keypoints are base-frame forward kinematics). Falls, body-velocity, tilt and
    drift changes in the same files show no hidden harm in any follow-up, including the signal test (body-velocity
    error +0.0003 m/s, tilt −0.002 rad). Height was not recorded by the evaluator before 2026-11-25.
  - score_v3 exceeds the per-frame fall cost on 7 of 107 never-falling train clips, so it is not monotone in falling.
    Capped at E_FAIL, it changes 0 clips in every Phase 1 subset but one (curatedtn at 85%: 1 of 93).
  - The observation normaliser's smallest std over all 29 finished runs is 0.010; no channel collapsed.
  **Pipeline v4** (`docs/PIPELINE.md`) applies to experiments preregistered after this amendment. It switches on
  three env corrections (Open Duck Playground patch 0015, `run_study.V4`), adds a monotone score_v4 and a body-frame
  push to the evaluator, and requires three seeds or a seed-aware interval for every claim. Every earlier result,
  the v10 ladder included, stays on the pipeline it was preregistered with (all switches off), and v4 numbers are not
  compared with earlier ones. **Dose ladder, added secondary analysis** (`curation/analysis/v10_trend.py`): each
  harm_k with a 95% interval that adds Phase 1's seed noise, and the least-squares slope of harm on k. A monotone
  trend is shown if the slope's interval is above 0 and harm_1 ≤ harm_3 ≤ harm_7. The primary rule of the 2026-11-29
  amendment (harm_k ≥ 0.10 on val) is unchanged. **Proposed next runs** (owner's approval needed, none launched): a
  k = 7 arm with separable copies (the same keypoint and contact errors, with an observation that tells them apart),
  which tests whether aliasing is what makes them harmful; seed replicates (seeds 1 and 2) of v10 clean and the dose
  nearest the bar; and pipeline v4 reruns of whichever comparisons the write-up rests on.
- 2026-11-29c, corrections to 2026-11-29 and 2026-11-29b, written before the k = 3 and k = 7 results and with the v10
  clean and k = 1 evaluations still unopened. The earlier text is left as written; where they differ, this one holds.
  - **Level.** 2026-11-29b restated the follow-ups at 95%; the study's level is 97.5%. At 97.5% with seed noise, two
    harm tests do not exclude 0.10: 23% broken (+0.043, upper 0.102) and the 25M-step budget (+0.021, upper 0.107).
    "Every single-seed harm test keeps its verdict" is withdrawn for those two: they stay "tolerated" under the
    pre-registered point rule, and are inconclusive as a bound. The knee row compares two clean sets and is not a
    harm test. `recheck.py` and `recheck.json` now report both levels, and the verdict uses 97.5%. The dose ladder's
    trend test keeps the 95% level it was registered with; 97.5% will be reported beside it.
  - **Falls and height.** "No hidden harm in any follow-up" is withdrawn. Falls changed by +20 of 420 (23% broken,
    97.5% clip bootstrap [0, +52], at the edge of noise) and +29 of 420 (systematic, [-12, +79], not distinguishable
    from noise). These intervals leave out seed noise. Height error was not recorded for the signal test, which altered
    height, and its velocity error was measured at the IMU site, so that test's base motion is not cleared.
  - **Bugs.** "No bug touches a reported comparison" is too strong. The reset angular velocity, the velocity point and
    the reset sampling affected every run alike, so they do not favour an arm by construction, but they could change
    how much a contamination hurts. Only reruns would show it.
  - **Velocity error.** The single start quoted in `PIPELINE.md` was picked for large roll and pitch rates and mixed
    two fixes. Measured over the clean v10x clips, the mean error per type is at most 0.002 m/s for nine of the 14
    types, 0.008 for bow, and 0.024 to 0.063 for walk and turn, dance, turn in place and twist.
  - **v10 gaits.** The ZMP check flags 61% of v10x walking frames (median clip), against 62% for v9x and 42% upstream.
    44 of 115 v9x clips have a knee crossing 0, and 0 of v10x. The bit-for-bit check failed first on broken copies
    made from walking clips; it was narrowed to exclude them, which 2026-11-29 did not foresee.
  - **Mid-ladder changes.** The env file and `eval_clips.py` were edited while k = 3 and k = 7 trained. Those two runs
    started before the edits, but they are evaluated with the new files, while clean and k = 1 were evaluated with the
    old ones. The old evaluator outputs matched on 3 val clips x 2 rollouts, and the env with the switches off matched
    on reward and state over 120 steps x 6 envs (CPU). All four checkpoints can be re-scored with one version.
  - **Not decided.** The three-seed rule in `PIPELINE.md` was not the owner's decision and is now marked as proposed.
- 2026-11-29d, gradient alignment (owner's decision), written before its library or any gradient is computed. It is a
  diagnostic on existing policies, not a training run. **Question:** to first order, a training step on clip group c
  changes the exam by step size x <g_c, g_exam>, where g is the PPO policy gradient. Do motions the robot cannot follow
  push against the exam (negative product), help it (positive) or neither? **Policy:** the v10 clean run (84 good clips)
  at its checkpoints nearest 14M, 43M, 101M and 202M steps. The gradient of a converged policy is near zero, so the
  early checkpoints carry the answer. **Exam:** the 42 val clips of `clips_v10x`. **Groups:** the good train clips in
  two random halves (positive control, seed 0); the 22 broken clips of `clips_v10x`; the 84 aliased copies of
  `clips_v10a1` (negative control: adding them is known to hurt); the good train clips played 1.5, 2 and 3 times faster
  (correct motions, harder by a known amount; scratch library, joints and base resampled, velocities recomputed).
  **Estimate:** stochastic rollouts of 60 steps from random start frames, no domain randomisation, GAE (gamma 0.97,
  lambda 0.95) with the run's critic, gradient of mean log-probability x advantage over the policy parameters; 16
  independent batches of 1,024 rollouts per group. **Reported:** the product <g_c, g_exam> / |g_exam|, divided by the
  same for the good train clips, the cosine, and 97.5% intervals from resampling batches of both sides. **Reading:** a
  group pushes against the exam if its interval is below 0 at two or more checkpoints. **Validity:** both halves of the
  good clips must be positive at the 14M or 43M checkpoint, and the aliased copies must be below the good clips there;
  otherwise the method is judged too noisy and nothing is concluded. **Limits:** first order; plain gradient (training
  uses Adam, clipped steps and normalised advantages); the critic never saw the new groups; one run. **Prediction:**
  faster clips at 1.5x positive, at 3x near zero; the aliased copies negative once the policy tracks well.
