# Exploration log

From 2026-11-29 (owner's decision) exploratory experiments have no pass bars. Each gets one entry here, committed before
its runs: the question, what is run and what is plotted. Their results are reported as observations. A pattern we want to
claim is then written down with an expected size and confirmed once, with new runs on clips no exploration has used.
Exploration uses the val and test clips of `clips_v10x`, which earlier work has already looked at; the final exam will be
fresh motions. Confirmatory experiments stay pre-registered (`PREREG_V3.md`).

## X1 (2026-11-29): are impossible motions a poor use of limited practice?

Impossible = unavoidable joint error U above 0.10 rad: the error any controller must make because a target is outside the
joint's command range or moves faster than the env's target rate limit (definition and formula in `make_explore.py`).
Library `clips_x1`, keypoint set v2. Arms: **A** the good train clips (U up to 0.10); **V** A + 162 impossible versions of
them; **D** A + 162 impossible motions from families that are not in the good set. Impossible clips: too fast, too big or
both, at U = 0.1, 0.2 and 0.4 rad, 18 per cell. PPO from scratch, 200M steps, seed 0, a checkpoint every 3.6M steps
(16 of them scored, dense early, because the error was nearly flat after about 100M steps in earlier runs), uniform sampling, the pipeline v4
env fixes plus start poses clipped to the joint range. Plot the error on the ordinary good val and test clips at the
scored checkpoints, against total steps and against the measured steps spent on the good clips (`step_share.py`), by type,
with falls and the body-velocity, height and tilt errors. Equal total steps shows what including impossible clips costs;
equal practice on the good clips separates lost time from interference. One run each, so differences near the run-to-run
noise (about 0.02 to 0.03 in e) are not readable.

## X1b (2026-11-30): second seed, impossible clips without a clean twin, larger libraries

Follow-ups of X1, 100M steps each (a prefix of the 200M schedule, 12 checkpoints of 3.6M to 97.3M steps scored), same
learner and exam. Written after seed 0 of X1 was scored (A and V read, D not yet) and while seed 1 of A was being scored
(not read); every other run below starts after this entry.

- **Second seed:** A, V and D with seed 1. Two seeds show the size of the seed differences; they do not give an interval.
- **Clean twin:** A42 = every second good train clip of each type (42 clips, 3 per type); V42 = A42 + the 84 impossible
  versions of those 42; W42 = A42 + the 78 impossible versions of the other 42, whose clean originals are not trained on.
  (Found 30 Nov, after scoring: the clip names list the two speeds of a motion next to each other, so "every second clip"
  split ten types cleanly by gait or speed. A42 kept the gentle walks, side steps and turns, the normal marches, the fast
  crouches, bows and head moves and the half-speed sways, and dropped the other speed; hop, dance, headbang and twist were
  mixed, stomp and kick have one clip each, of which A42 kept the kick. So W42 adds impossible versions of the other speed.
  The 1 Hz sways were dropped, and A42 and V42 fall on fast sways of the exam. V42 - A42 shares the good clips, though
  A42's falls on fast sways flatter V42's late values; the reading of W42, and of A42 against A, has to carry this.)
  Seed 0. V42 - A42 is the effect of impossible clips beside their clean versions, W42 - A42 without them, and W42 against
  A (84 clips, all clean) asks how much of a clean motion its impossible version can replace.
- **Larger libraries:** `clips_x1b2`, the same good clips and exam (checked bit for bit) with impossible clips at six levels
  (0.1, 0.15, 0.2, 0.25, 0.3, 0.4 rad): 324 versions (V) and 648 different motions (D), so the good clips are 21% and 11%
  of the training list instead of 34%. Seed 0. `clips_x1b4` (built 30 Nov, checked the same way) doubles
  the cells where possible: 632 versions and 1296 different motions, so the good clips are 12% and 6% of the list. Of the 324 versions of b2, 61 have a near copy
  (joint rms below 0.02 rad) elsewhere in the set, and of the 632 of b4, 206, because only 84 clips are the sources: the larger
  sets add less variety than clips. Adding good clips would
  be a different question and is not part of this.

Main reading, fixed for X1 before any coverage number of A or V was computed, after their early mean and per-type e had been seen: skill of a motion = the smallest of the
part scores 1 - error / error of standing still (joints: e, floor 0.25; travel: position error, if the reference moves
more than 0.05 m; turning: heading error, if it turns more than 0.2 rad), each clipped to [0, 1], times the share of
rollouts that did not fall; coverage at t = share of motions with skill of at least t, averaged within a type and then
over the 14 types; mean skill = the area under that curve. Also the worst type at 0.5, mean e, and falls. The contact
pattern is not in it: a policy that never leaves the ground can count a hop as done.

### Observations of X1 and X1b (30 Nov)

All numbers are mean skill on the 210 exam motions, seed 0 unless stated; A, V and D have a second seed. Two runs of
the same arm differ by up to 0.031 (A at 10.8M; 0.025 at 14.4M) and by up to 0.015 from 21.6M on. (Corrected 30 Nov: an earlier
version gave 0.015 to 0.02 for all checkpoints.) The possible
readings of X1 were written before; there was no pass bar, so these are observations to plan from, not tests.

- **Impossible clips slow learning (at equal total steps).** V and D are below A in all four seed pairings from 21.6M
  to 97.3M steps; the gap is 0.025 to 0.098 up to 64.9M and 0.009 to 0.025 at 86.5M and 97.3M, about the size of the seed spread. Steps to 0.9
  coverage (seeds 0 / 1): A 31.0 / 31.4M, V 44.2 / 43.3M, D 41.4 / 41.5M, i.e. V and D need 1.3 to 1.45 times the steps. At
  201.9M the arms are level (0.822, 0.824, 0.817; one seed, no second run that long). Falls are below 1% of rollouts, and only in the first three
  checkpoints of some runs, so falling does not explain the gap. (Corrected 30 Nov: "0% in all of them".)
- **The cost grows with the number of impossible clips.** V with 162, 324 and 632 versions: steps to 0.9 coverage 44.2, 62.2,
  80.5M (A 31.0M). D with 162, 648 and 1296 other motions: 41.4, 73.0M, not reached by 97M. Skill at 97.3M: V 0.806, 0.797,
  0.775; D 0.804, 0.760, 0.679 (A 0.821).
- **Clean twin (A42 / V42 / W42, one seed, see the note on the split above).** V42 minus A42 has the same shape as V minus A
  (-0.079 at 28.8M, -0.003 at 97.3M; without the sway type -0.012 at 97.3M). W42, versions of motions not trained clean, is
  behind A42 by up to -0.115 (28.8M) and equal to slightly behind at the end (-0.007; without sway -0.028). Adding the
  impossible versions of motions does not replace the clean motions: W42 is -0.092 at 28.8M and -0.034 at 97.3M against A.
- **Equal practice.** The measured share of steps on good clips (step_share.py, 2048 environments, 4 checkpoints): V 49% to
  43% as training proceeds, D 48% to 40%, b2 V 32 to 28%, b2 D 18 to 15%, b4 V 19 to 17%, b4 D 10 to 8%. At the same number
  of steps on good clips, the V and D arms are above A, more so for the larger sets (the
  V and D runs tie with A once they have about 45M good steps; b4 V at 97.3M total has 17.3M good steps
  and skill 0.775; A with 17.3M good steps has about 0.50 or 0.48). So impossible clips teach something that is useful on the
  exam, or their extra updates do: the runs have about 2 to 12 times the total steps of A at equal good steps, and the
  control with the updates held fixed was not run. This does not say how to weight the two effects.
- **Where the cost sits.** At 97.3M the types without travel or turning are nearly unaffected; the loss is in turning in place (A 0.73,
  b4 V 0.48, b4 D 0.25), side steps (0.84, 0.74, 0.59), walking back (0.84, 0.75, 0.54) and the walks. Headbang at 28.8M goes the
  other way for V (0.36 A, 0.52 V; seed 0).
- The early 3.6M values put A behind all others by 0.03 to 0.05 in each pair; nothing is built on it.
- The contact pattern is not in the skill, so a hop can count as done without leaving the ground.

## X2, step 1 (2026-11-30): how early does a policy trained on everything tell impossible from good clips?

A scorer that is trained on everything and thrown away costs more steps than the selection saves in most of the X1b cases. If
the clips can be scored early and the same policy continued on the selected ones, the scorer's steps are not lost. This step
trains nothing: it scores the training clips with checkpoints that exist. Written before any training-clip score of these
checkpoints was computed (their exam results are known, see X1b).

- **Runs:** b2 V (84 good, 324 impossible versions) and b2 D (84 good, 648 impossible motions of other kinds), seed 0, at 3.6,
  7.2, 10.8, 14.4, 21.6 and 28.8M steps. Every training clip, from frame 0, 10 rollouts, deterministic.
- **Scores (low = keep):** raw e; e ranked within the motion type (no labels used); progress = e now / e at about half the
  steps (7.2 vs 3.6, 14.4 vs 7.2, 28.8 vs 14.4; 10.8 vs 3.6 and 21.6 vs 10.8 are further apart and only shown). Also score_v2
  (e plus travel and heading), because e is blind to both.
- **References:** zero action (the reference played open loop, no policy), random order, and the unavoidable error U, which is
  perfect here by construction because the impossible clips were defined with it.
- **Read:** AUC of good against impossible; how many of the 84 good clips are among the 84 best scored; how many of the 14 types
  lose all their good clips then; the share of good clips thrown away when half the list is kept; for V, how often an
  impossible version scores worse than its own good original; all by impossibility level.
- **Moment:** for each score, the earliest checkpoint whose AUC on V is within 0.02 of its AUC at 28.8M; D is read at that
  checkpoint. No pass bar. The result decides whether a fine-tuning pilot is worth running.
- **Known limits:** in D the type gives the label away (the impossible motions are six families without good clips), so the
  within-type score is only read on V. V's impossible versions are uneven over the types (hop 6, twist 40). One seed.

### Observations of X2, step 1 (30 Nov)

One seed, one library (b2), 14 scorings. AUC = chance that an impossible clip scores worse than a good one. "Kept" = good clips
among the 84 best scored (random: 17 on V, 10 on D).

| | V AUC | V kept | V types without a good clip | D AUC | D kept | D types without a good clip |
|---|---|---|---|---|---|---|
| no policy (zero action), raw e | 0.908 | 54 | 0 | 0.961 | 60 | 0 |
| 3.6M, raw e | 0.941 | 62 | 0 | 0.951 | 53 | 1 |
| 7.2M, raw e | 0.923 | 57 | 0 | 0.957 | 55 | 1 |
| 14.4M, raw e | 0.922 | 51 | 4 | 0.946 | 48 | 2 |
| 28.8M, raw e | 0.922 | 50 | 5 | 0.959 | 48 | 3 |
| no policy, e within type | 0.943 | 62 | 0 | - | - | - |
| 3.6M / 7.2M / 14.4M / 28.8M, within type | 0.947 / 0.955 / 0.971 / 0.970 | 64 / 64 / 69 / 69 | 0 | - | - | - |
| 14.4M / 28.8M, progress | 0.769 / 0.892 | 44 / 47 | 5 / 5 | 0.858 / 0.936 | 30 / 45 | 6 / 5 |
| 14.4M / 28.8M, score_v2 | 0.746 / 0.771 | 49 / 51 | 5 / 5 | 0.839 / 0.862 | 43 / 46 | 6 / 5 |

- **No policy is enough for most of it.** Playing the reference open loop gives a raw AUC of 0.91 (V) and 0.96 (D). On D it keeps
  more good clips (60) than any policy checkpoint (48 to 55); on V only the barely trained 3.6M and 7.2M policies keep more (62 and 57 against 54).
- **More training does not improve raw e as a selector.** It falls from 62 to 50 kept on V, and by 14.4M no good side step or
  walk is among the 84 (their e, 0.6 to 0.7, is above that of many impossible in-place clips).
- **Comparing within the type removes that.** The 14.4M within-type score keeps 69 of 84; 70 is the most this rule can keep on V, because
  it keeps about the same share of every type while the share of good clips differs by type. The no-policy version keeps 62, the loss being
  mostly headbang (1 of 6). Over the types the AUC rises from 0.968 (no policy) to 0.997 (14.4M).
- **Progress and score_v2 have a lower AUC** than raw e at every checkpoint (score_v2 keeps 48 to 51 good clips on V, about
  as many as raw e from 10.8M on, but loses five types at all of them).
- **The mild level is the hard one.** AUC at U = 0.1: 0.73 to 0.82 for raw e on V, 0.79 to 0.90 within type, 0.86 to 0.89 for raw e on D.
- **Keeping half the list throws away at most 2% of the good clips** for raw e, so a cautious cut loses little but keeps many
  impossible clips.
- The earliest moment by the rule in the entry is 3.6M for raw e and 7.2M for within type on V; progress and score_v2 only 28.8M.
- Limits as in the entry: U (and the type label on D) is perfect by construction; the impossible clips here are all joint-range or
  joint-speed ones, which open-loop playback and U see directly. Whether a trained policy finds balance or contact
  problems that open-loop playback cannot was not tested.

## X2, pilot (2026-11-30): train on everything to 14.4M, select, continue the same policy

Written before any run of the pilot starts (step 1 above is known). Parent: the b2 V run (84 good and 324 impossible versions), seed 0,
at 14.4M steps. Six arms continue from it for 50.5M steps (64.9M in total) with the settings of X1; every arm restarts in the same
way (policy, value network and input normaliser are restored, the Adam state is not, so also "everything" goes through a restart).
Seed 0. One policy per arm, so a difference between two arms below about 0.02 to 0.03 in skill (the spread of two runs of the same
arm after 14M steps) is not read, and nothing is claimed beyond this library.

- **Everything:** the 408 clips. **Perfect:** the 84 good clips.
- **Within, 14.4M:** the 84 clips with the lowest error relative to their motion type, from the parent policy. **Within, no policy:** the same
  from the zero-action playback. **Raw, 14.4M:** the 84 lowest raw errors (it has no good clip of four types). **Random:** 84 of the 408.
- The five selected arms all keep 84 clips, so only the choice differs; 84 is the number of good clips, which a user would not know.
- **Measured:** exam (210 motions) mean skill and 0.9 coverage, type by type, at total steps 18.0, 21.6, 25.2, 28.8, 36.0, 43.3, 50.5, 57.7 and
  64.9M, counted from 0, so the parent's 14.4M steps are in every arm's cost. Main: total steps to 0.9 coverage and mean
  skill at 28.8, 43.3 and 64.9M. Also b2 V from scratch (to compare with "everything" restarted) and A from scratch.
- **Possible readings, not bars:** a selected arm near Perfect means the choice is good; near Random, that it carried no information;
  below Everything, that it dropped good clips that cost more than the impossible ones it removed. If Perfect itself is not faster than
  Everything, curating at 14.4M is pointless whatever the score. Perfect against A from scratch shows the cost of the first 14.4M
  steps on everything.
- **Limits:** one library, one parent, one seed, only joint-range and joint-speed impossibility; U is perfect here.

### Observations of the X2 pilot (30 Nov)

Six arms, one seed, all restarted from the same parent (b2 V at 14.4M). The restart is exact (policy, value network and normaliser
identical to the parent; only the Adam state is new), and "everything" tracks b2 V from scratch to within 0.015 in mean skill
(0.001 to 0.015 at the steps they share).

| | skill at 28.8M | 43.3M | 64.9M | total steps to 0.9 coverage | to skill 0.7 |
|---|---|---|---|---|---|
| Everything | 0.596 | 0.669 | 0.734 | 59.0M | 50.2M |
| Perfect | 0.656 | 0.762 | 0.814 | 34.8M | 33.3M |
| Within type, 14.4M policy | 0.656 | 0.776 | 0.813 | 34.7M | 33.0M |
| Within type, no policy | 0.662 | 0.756 | 0.798 | 37.1M | 34.0M |
| Raw error, 14.4M policy | 0.546 | 0.576 | 0.580 | not by 64.9M | not |
| Random | 0.530 | 0.585 | 0.638 | not by 64.9M | not |
| (A from scratch, seeds 0 / 1) | 0.689 / 0.702 | 0.793 / 0.784 | 0.812 / 0.812 | 31.0 / 31.4M | 29.8 / 28.7M |

- **Within-type selection by the 14.4M policy is as good as the perfect selection** here (34.7 and 34.8M to 0.9 coverage; skill within
  0.020 at every scored step, not readable). It saves 24M of 59M total steps, counted from 0 including the 14.4M.
- **The free selection (no policy) saves about as much** (37.1M), a little less: it is behind Perfect by 0.016 at 64.9M (at most 0.017), mostly on headbang (0.53
  against 0.67), the type where it kept only 1 of 6 good clips. The difference is within what one seed can show.
- **Raw error selection is worse than everything and, at the end, worse than random** (0.580 against 0.734 and 0.638 at 64.9M). It left
  out every walk and side step and kept one turn; at 64.9M their skill is 0.11 to 0.20. It is below random from 43.3M on.
- **The perfect selection did not beat training on everything by much at 18M (+0.011) and by 0.06 to 0.10 from 21.6M on.**
- The saving of perfect or within-type selection is also shown as skill, not only as steps to 0.9 coverage, because raw and random
  never reach it.
- Limits: one seed, one parent, one library; the number of clips kept (84) is the true number of good clips, which is not known in
  practice; the impossibility is kinematic, where the free selection is a fair competitor of the policy; only 64.9M total steps.

## X2, pilot seed 1 (2026-11-30): the same procedure from a new parent

Written before any run of it starts; seed 0 of the pilot (above) is known. The parent is trained again from scratch with seed 1 on the 408
b2 V clips to 14.4M steps (same settings and checkpoint spacing, so it is a prefix of a 100M run), its training clips are scored as in
step 1, and the lists are made from its own scores. Arms: Everything, within type (14.4M policy), within type (no policy; the same list
as in seed 0 since it does not depend on the parent) and raw error (14.4M policy), continued to 64.9M total steps. Perfect, Random and an
arm that keeps 50% are not run. Reported as it comes: the number of good clips in each list, skill at 28.8, 43.3 and 64.9M and steps to 0.9
coverage, next to seed 0. Two seeds show the size of the differences between runs; they do not give an interval.

## Phase 1 (2026-11-30): early within-type selection, seeds 1 to 3

Written before seeds 2 and 3 and the added arms of seed 1 start; seed 1's four arms (Everything, within type, within type without a policy,
raw error) were launched earlier today (section above) and their results had not been read. Seed 0 of the pilot was read and used to
choose this design (score at 14.4M, within-type rank, arms), so **seed 0 is development data; seeds 1, 2 and 3 are the test.** Seeds are never mixed with
seed 0 in a claim. Each seed has its own parent (trained from scratch on the 408 clips of b2 V to 14.4M steps), its own
scores and lists, and the same seven arms, each continued to 64.9M total steps (restart of policy, value, normaliser; new
Adam state in every arm).

- **Arms:** Everything (408 clips); Perfect (84 good); Random (84 of 408, its own draw per seed); Raw error (84 lowest raw e); Within type
  (84 lowest e relative to the motion type, 14.4M policy); Within type, no policy (84, open-loop playback; the same list for every
  seed); Within type 50% (the 204 lowest within-type ranks, 14.4M policy), because the right number is not known in practice.
- **Reported per seed (seeds 1 to 3):** total steps to 0.9 coverage, counted from 0; skill at 28.8, 43.3 and 64.9M; the same
  for the five walking, turning and side-step types (named beforehand); falls; number of good clips in each list.
- **Read as:** within-type against Everything, Random and Raw (does it help), against Perfect (does it reach the ceiling), against no
  policy (is the policy needed), and at 50% against 84 (is the number needed). Three seeds show spread, not an interval; no threshold is set.
- **Limits:** the exam motions (210) were used during development and are not a fresh exam; one library (kinematic impossibility only);
  the selection number (84) is known for five of the arms.

## Development look (2026-11-30): types without labels

Question: in an unlabelled human dataset there are no motion types, so what would "within type" mean? Not planned before, done on seed 0's
14.4M scores (b2 V and D, the development data), no training. Each clip's error is compared with clips that are near it in a descriptor of its
reference motion (kNN rank of the error, k = 10, 20, 40; k-means with 8, 14, 20 clusters and the within-cluster rank). Two
descriptors were tried (18 settings per library, so a good one among them is not a result): *full* (joint spread and speed,
travel, contacts) and *invariant* (which joints move and by what share, direction of travel and turning as shares, contact
pattern; no absolute amplitude or speed, so a clip sped up or enlarged stays near its original).

- V: invariant descriptor keeps 63 to 70 of the 84 good clips (labelled types: 69, raw error: 51); the full descriptor keeps 26 to 43, because the
  impossible clips that are faster or larger then form their own groups and are kept in proportion.
- D: the within-type rank on labels is useless (14 of 84 good clips, 10 is chance), because the impossible motions are families of
  their own; with the invariant descriptor and 8 clusters 46, against 48 for the raw error. Within-type ranking cannot remove a whole
  infeasible type, raw error can.
- Not tested: a rule that combines both, other descriptors, unlabelled human data.

## Ratio study (2026-11-30): feasible to infeasible clips, seed 1

Written before any run of it starts (Phase 1 seed 1 read for its four first arms; seeds 2 and 3 running). Question: how does the cost of infeasible clips, and the
saving of type-normalised selection, change with the number of infeasible clips?

- **Libraries:** the 84 feasible clips with 84, 162 and 324 infeasible versions (the 324 is Phase 1's seed 1, already run), as subsets of the same
  324 versions, balanced over the three kinds and six levels (draw fixed, rng seed 0), so only the number changes; and with 632 versions (`clips_x1b4`), which has
  other levels-cell counts and near copies, so it is a separate point.
- **Per ratio:** a parent trained from scratch on the list to 14.4M (seed 1), its clips scored, five arms continued to 64.9M: Everything, Perfect,
  type-normalised by the parent (14.4M), type-normalised without a policy, raw error; 84 clips kept in the selecting arms.
- **Measured:** as Phase 1 (total steps to 0.9 coverage, skill at 28.8, 43.3 and 64.9M, by type). One seed, so only trends over the
  number of infeasible clips are read, none of them between neighbouring points.
- **Note:** the number kept (84) equals the number of feasible clips at every ratio, so a user would not know it; no 50% arm here.

### Observations of Phase 1 (1 Dec)

Seeds 1 to 3, seven arms each, from the plan above; no run failed. Seed 0 is development data and not in the numbers. Means of three seeds at 64.9M steps;
steps until 0.9 coverage with the lowest and highest seed. Skill, then the mean over the five walking, turning and side-step types.

| | feasible kept | skill | walk/turn | steps to 0.9 coverage |
|---|---|---|---|---|
| Perfect | 84 / 84 | 0.811 | 0.80 | 32.4M (30.2 to 34.2) |
| Type-normalised, 14.4M policy | 67 / 84 (65, 70, 66) | 0.802 | 0.79 | 34.8M (34.5 to 35.3) |
| Type-normalised, no policy | 62 / 84 | 0.791 | 0.78 | 39.3M (34.4 to 46.9) |
| Type-normalised, half of the clips | 83 / 204 (81, 84, 83) | 0.778 | 0.73 | 44.0M (43.0 to 45.8) |
| Everything | 84 / 408 | 0.736 | 0.61 | 61.0, 61.3M, not by 64.9M (0.895 at the end) |
| Random | 13 / 84 (14, 9, 16) | 0.661 | 0.45 | not by 64.9M in any seed |
| Raw error, 14.4M policy | 51 / 84 (48, 54, 52) | 0.606 | 0.22 | not by 64.9M in any seed |

- Type-normalised selection is 0.06 to 0.07 in skill above Everything in every seed and reaches 0.9 coverage in 42 and 44% fewer steps in
  seeds 2 and 3 (at least 47% in seed 1, where Everything does not reach it). It is 0.009 below Perfect in skill and 2.4M steps behind.
- Raw error is below Everything in every seed. Random is above raw error in seeds 1 and 2, below in seed 3, and above on average.
- Head motions lose: the type-normalised list keeps 1, 6 and 2 of the 6 feasible head clips (seeds 1, 2, 3); head skill is 0.66, 0.73 and 0.62
  against 0.73, 0.70 and 0.72 for Everything. The 14.4M policy cannot yet tell feasible from infeasible head motions.
- No policy: lower in skill by 0.011, steps vary more, headbang lower (0.48 against 0.67); falls up to 2.3% at a checkpoint.
- Half of the clips costs about 9M steps against 84 (44.0 against 34.8M) and is still 17M below Everything.
- Read as observations: three seeds, one library, the exam was used in development, the number kept (84) is known for five of the arms, and the arms
  were chosen on seed 0.

### Observations of the ratio study (1 Dec)

Seed 1, one run per arm and ratio (84, 162, 324, 632 infeasible clips beside the 84 feasible; 324 is Phase 1's seed 1). No run failed. Steps until 0.9
coverage / skill at 64.9M / feasible clips among the 84 kept (selecting arms).

| infeasible clips | 84 | 162 | 324 | 632 |
|---|---|---|---|---|
| Everything | 39.9M / 0.793 | 52.1M / 0.763 | not by 64.9M / 0.733 | not by 64.9M / 0.691 |
| Type-normalised, 14.4M policy | 33.6M / 0.807 / 75 | 33.0M / 0.809 / 72 | 34.6M / 0.800 / 65 | 40.5M / 0.787 / 60 |
| Type-normalised, no policy | 33.9M / 0.803 / 73 | 36.8M / 0.787 / 64 | 36.8M / 0.796 / 62 | 45.5M / 0.771 / 56 |
| Raw error, 14.4M policy | 34.4M / 0.781 / 72 | 39.0M / 0.783 / 65 | not by 64.9M / 0.586 / 48 | not by 64.9M / 0.564 / 39 |
| Perfect | 31.9M / 0.808 | 33.2M / 0.806 | 32.8M / 0.810 | 32.1M / 0.810 |

- Everything gets slower with every step (39.9M, 52.1M, then not within 64.9M), type-normalised stays near Perfect up to 324 and loses at 632 (40.5M).
- Raw error works at 84 and 162 infeasible clips (34.4M and 39.0M, every type still present) and collapses at 324 and 632, where it has no feasible clip
  of the walking types (at 632 also none of bow, side step and turn in place). So the failure of raw error depends on the ratio.
- At 632 the type-normalised list keeps 60 of 84 feasible clips; with the no-policy score 56.
- One seed, and the 632 library differs from the other three (near copies, cell counts). Trends only, no difference between neighbouring points is read. The
  number kept (84) is the true number of feasible clips at every ratio.

## Ratio study, seeds 2 and 3 (2026-12-01)

Written before any run of it starts; seed 1 of the ratio study (above) and Phase 1's three seeds are known. The same study for seeds 2 and 3: a new
parent per ratio and seed, trained from scratch on the same fixed clip lists (the balanced 84 and 162 subsets and the 632 library of seed 1, so only
the policy changes between seeds), its own scores and lists, and the same five arms to 64.9M steps. The 324 point of seeds 2 and 3 is
Phase 1's. The open-loop scores are those of the clips and do not depend on the parent.

- Reported as it comes, next to seed 1: per ratio and seed, total steps to 0.9 coverage, skill at 28.8, 43.3 and 64.9M, the walking and turning
  mean, the number of feasible clips in each list. Three seeds show spread, not an interval; trends over the ratio are read across all
  three seeds, differences between neighbouring points are not.
- Same limits as seed 1: the 632 library has near copies and other cell counts, the number kept (84) is known at every ratio, exam used in
  development.

## Phase 2 (2026-12-01): type-normalised selection with off-policy learners, seed 1

Written before any run of it starts (Phase 1 and the ratio study are known). Question: does early type-normalised selection help other learners as it helps PPO?

- **Learners:** FastTD3 and FastSAC, the two off-policy learners that passed the competence gate of the earlier study (Phase 2 v2); their best configuration
  of that gate (FastTD3 defaults, FastSAC with discount 0.97), not tuned again for this library. ARS and plain SAC did not pass; DAgger is not run (it copies a PPO teacher).
- **Continuing:** `curation/study/resume_alt.py` continues a saved policy: networks and normalisers restored, new optimisers (as in the PPO
  arms), replay buffer refilled with the restored policy for 128 vector steps before the first update, checkpoints every 3.6M env steps. Smoke-tested on the CPU for
  both learners (with learning off the restored networks end equal to the parent's).
- **Protocol:** as Phase 1 of PPO. A parent per learner, trained from scratch on the 408 clips of b2 V to 14.4M env steps, scores the clips, then four arms
  continue from it to 64.9M env steps: Everything, Perfect, type-normalised (84 clips), raw error (84 clips). Same exam (210 motions), 1024 parallel environments
  (the learners' own number; PPO has 8192), so the number of gradient updates per env step differs from PPO and is not equal.
- **Gate, before the other arms:** the Everything arm must reach a mean skill of 0.36 (half of PPO's 0.73 at 64.9M) and no more than 20% falls at its last
  checkpoint. Otherwise the learner is reported as not following the library at this budget and no other arm is run.
- **Seeds:** seed 1 only. One seed is a first look; nothing is concluded about a learner beyond "follows" or "does not follow" and the direction of the arms.
- **Reported:** total env steps to 0.9 coverage, skill at 28.8, 43.3 and 64.9M, walking and turning mean, by learner, next to PPO's seed 1 numbers.
