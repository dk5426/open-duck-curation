# Scripts of the exploration and Phase 1 runs

Run logs, results and the libraries (data/clips_x1, clips_x1b2, clips_x1b4) are not all in the repository yet. The scripts are
as they ran on the training machine: they expect `OPENDUCK_ROOT` to point at the folder that holds this repository (as
`open-duck-curation`), the trainer fork (`Open_Duck_Playground`, with local changes that are not published) and `diag/`, with these
files in `diag/`. The entry for each experiment is in `docs/EXPLORATION.md`, written before its runs.

- X1 and X1b: `x1_night.py` (queue, `x1_jobs.json`), `x1_stats.py` (skill, coverage), `x1b_table.py`, `x1b_compare.py`, `x1_equal.py`,
  `x1b_equal.py`, `x1b_thr.py`, `x1b_detail.py`, `x1b_shares.py`, `x1b_cmp42.py`, `x1b_cmpb.py`, `x1b_sway.py`, `x1_motion_check.py`
- X2: `x2_score.py`, `x2_zero.py`, `x2_an.py` (early scoring), `x2_lists.py`, `x2_pilot.py`, `x2_pilot_an.py` (pilot), `types_an.py`
  (development look), `x2_lists_seed.py`, `x2_phase1.py`, `x2_phase1_an.py`, `x2_phase1_finish.sh` (Phase 1), `x2_ratio.py`,
  `x2_ratio_lists.py` (ratio study), `phase1_report.py` (figure and table), `imp_anim.py` (animations of the infeasible clips)
