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
