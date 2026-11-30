# Pipeline v4: how we train, evaluate and curate

This is the final pipeline after the method audit of 2026-11-29 (PREREG v3 amendment 2026-11-29b). It is the earlier
pipeline (v3) with three environment fixes (two bugs and the reset sampling), a fall-safe selection score, a robot-relative push
test and stricter statistics. Corrected 2026-11-29c (PREREG v3); no training run has used v4 yet. Every result before this date ran on v3, and v3 stays reproducible: each correction is a switch, and all
switches off give exactly the old environment (checked: identical rewards and states over 120 steps × 6 envs).

## 1. Clips

| Step | Tool | Check |
|---|---|---|
| Walking clips from the Placo generator at the robot's posture (height 0.205 m, 2 cm lift, 0.22 / 0.26 s single support) | `curation/clips/make_v9.py --gait-set v10` | `curation/analysis/gait_audit.py` against `robot_logs/`: median knee within 0.10 rad of the robot's, no backward knee, knee speed at most twice the robot's |
| Other motion types (IK and keyframed) | `make_v9.py` (unchanged since v9) | `make_library.check_clip`, `dynamic_check.py` |
| Split by source: 84 clean train, 42 val, 168 test, 14 types | fixed in `make_v9.py` | `make_v9.py --verify` (no source in two splits, every joint moves in train) |
| Contaminated libraries | `make_v9.py --contaminate / --systematic / --signals / --aliased / --aliased-legs` | `--verify` checks every copy against its clean clip, bit for bit |

The ZMP balance check flags 42% of the frames of the upstream walking clips the real robot learned from, so it is not
used to judge walking clips. (It flags 61% of v10x's walking frames at the median clip, against 62% for v9x and 42%
upstream, so v10 is not better by this measure.)

## 2. Training

PPO (brax 0.12.4, Phase 1 base configuration): 8192 envs, unroll 20, 32 minibatches, 4 epochs, lr 3e-4, entropy
0.005, γ 0.97, λ 0.95, actor and critic 512-256-128, observation normalisation, 200M steps. The env is
`playground/open_duck_mini_v2/tracking.py` (Open Duck Playground patches 0010-0015):

- action = q_ref(t+1) + 0.25 · a (feed-forward), 0-1 step action delay, 0.105 rad per-step rate limit;
- actor sees proprioception, the reference joints now and 5 / 10 / 20 frames ahead, reference body velocity, yaw
  rate and height; the critic also sees base velocity, gravity, height, forces, contacts and clip progress;
- reward: Gaussian terms on legs, head, body-frame keypoints, velocity, yaw rate, height, orientation, plus contacts,
  alive and penalties; per-clip tolerances clip(0.5 × amplitude, floor, cap);
- start at the clip start or (p = 0.5) a random frame, random yaw; end on a fall (tilt or height) or at the clip end.

**v4 switches** (pass `env={"TRACKING_OVERRIDES": json.dumps(run_study.V4)}` to `Scheduler.submit`; the run records
them in `learner.json` and `eval_clips.py` applies them):

| Switch | Bug in v3 | Measured |
|---|---|---|
| `fixes.reset_angvel_body` | reset wrote the reference's body-frame angular velocity after rotating it into the world frame; MuJoCo's free joint reads it in the body frame, so roll and pitch rates were mixed by the random yaw | one start, picked for its large roll and pitch rates (not typical): reference (−0.166, 0.041, −0.650) rad/s, v3 set (−0.063, −0.154, −0.651), v4 sets the reference |
| `fixes.vel_at_base` | the velocity reward and observation used the IMU site, 8 cm from the base origin where the reference velocity is measured, adding ω × r on every turn and sway | horizontal size of ω × r on the clean v10x clips, mean per type: twist 0.063, turn in place 0.037, dance 0.030, walk and turn 0.024, bow 0.008 m/s, at most 0.002 for the rest (the reward's tolerance is 0.08) |
| `fixes.resample_on_reset` | the auto-reset wrapper replays an episode's first state, so each env kept one clip, start frame and yaw until the next full reset (15 draws per env per run) | test, 6 envs × 120 steps: 20 distinct (clip, start) pairs against 6 |

## 3. Evaluation (`curation/eval/eval_clips.py`)

Every clip from frame 0, 10 rollouts, deterministic actions, final checkpoint, domain randomisation off.

- **e** (primary, unchanged) = legs rms / 0.10 rad + keypoints / 0.02 m per frame, 3.0 per frame after a fall. It is a
  function of the joint angles only, so every result also reports falls, body-velocity error, height error, tilt and
  drift (`pos_err`, `yaw_err`), which the same file already holds.
- **score_v4** (selection) = score_v3 with each frame capped at 3.0 before the fall rule, so falling never scores better
  than staying up. score_v3 is kept for comparison with earlier results.
- Perturbations: `--push` along world y by default (direction random relative to the robot), `--push-frame body` along
  the robot's lateral axis. `--friction 0.6` gives μ 0.36, inside the training range, so it is not an unseen surface.

## 4. Curation and comparison

- Scorer: PPO on all train clips, each train clip scored over 10 rollouts; three scorer seeds averaged.
- Selectors: score rank, type-normalised score (score / median of the same type's val clips), random (equal size),
  each with the coverage rule (`run_curve.with_coverage`: every judged type keeps a clip). Keep fraction fixed before
  any result (Phase 1: 55%, chosen on val).
- Comparison: held-out test clips, paired per clip, the difference's 97.5% clip-and-seed bootstrap interval
  (`compare_conditions.py`).

## 5. Statistics rules

- Proposed, not adopted (owner's decision pending): three seeds per arm for a primary claim, with clips and seeds
  resampled (`compare_conditions.boot_ci`). Until then, one seed per condition with the interval below.
- A single-seed result is reported with the seed-aware interval: clip-bootstrap variance plus 2 σ_seed², σ_seed from
  Phase 1 (`curation/analysis/recheck.py`: val 0.0139, test 0.0069).
- A dose design is judged by the slope across doses with the same two noise sources (`v10_trend.py`), not by one arm.
- Per run: `curation/analysis/check_normaliser.py` (no observation channel with std below 1e-3).

## 6. Kept on purpose

The audit found these differ from the large published trackers. They are kept, because they define the learner the
study is about, and changing them changes the question:

| Choice | Published practice | Why kept |
|---|---|---|
| Uniform clip sampling | failure-weighted (BeyondMimic, PHC, ProtoMotions, GMT) | adaptive sampling is itself a soft form of curation and would confound the comparison; it can be tested as its own arm |
| End only on a fall | also end on tracking deviation (0.25-0.5 m on human-sized robots) | no published threshold for a 0.35 m robot; it would change which clips count as failures |
| Per-clip reward tolerances | fixed or adaptive (PBHC) tolerances | lets small and large motions share one reward scale; noisy clips get looser tolerances during training only |
| γ 0.97, 200M steps | γ 0.99, billions of steps | Open Duck Playground's defaults; the trained policies track the val clips at e ≈ 0.4 |

These choices make a bad clip harder to hurt the rest (section 3 of the report "When do bad motion clips hurt a
tracking policy?"), so the study's conclusions hold for this learner and are not claimed for failure-weighted
trackers.
