# Model checks: parameter recovery (Figures S1–S3) and posterior predictive checks (S4–S6)

| File | What it does |
|---|---|
| `task_models.py` | The three models as plain functions: replay observed trials (predictive checks) or simulate new choices (recovery) |
| `verify_models_against_stan.py` | Recomputes the log posterior of posterior draws with those functions and compares it with CmdStan's `lp__` |
| `parameter_recovery.py` | Simulates synthetic participants on the tasks' own structures, refits the Stan model, compares posterior means with the true values |
| `posterior_predictive_checks.py` | Replays every participant's trials with their posterior-mean parameters; Figures S4–S6 and `results/ppc_summary.csv` |
| `results/` | `recovery_<task>_{summary,subject_level}.csv` and `_metadata.json`, `ppc_summary.csv`, `verification_against_stan.txt` |

```bash
python analysis/model_checks/posterior_predictive_checks.py --task all                       # seconds
python analysis/model_checks/verify_models_against_stan.py --task risk --posterior-sample data/parameter_estimates/risk/<joint posterior sample>
python analysis/model_checks/parameter_recovery.py --task risk --n 500                       # about 45 min
python analysis/model_checks/parameter_recovery.py --task pit --n 250 --iter-warmup 500 --iter-sampling 500 --seed 20261101 --tag b1 &   # about 1 h per batch
python analysis/model_checks/parameter_recovery.py --task pit --n 250 --iter-warmup 500 --iter-sampling 500 --seed 20261102 --tag b2 &
wait; python analysis/model_checks/parameter_recovery.py --task pit --combine b1 b2          # pool the two batches (N = 500)
# the same on the task's real stimulus sequences (Figure S2b; about 3.5 h per batch): --task pit_real, tags b1 / b2, then --task pit_real --combine b1 b2
python analysis/model_checks/parameter_recovery.py --task twostep --n 300 --iter-warmup 1000 --iter-sampling 500 --adapt-delta 0.95 --max-treedepth 10 --seed 20261101 --tag b1 &   # about 6–9 h per batch
python analysis/model_checks/parameter_recovery.py --task twostep --n 200 --iter-warmup 1000 --iter-sampling 500 --adapt-delta 0.95 --max-treedepth 10 --seed 20261102 --tag b2 &
wait; python analysis/model_checks/parameter_recovery.py --task twostep --combine b1 b2
python analysis/model_checks/pit_recovery_sensitivity.py                                    # optional: PIT recovery vs. task structure and feedback, about 35 min
```

## Recovery protocol (as in the Supplementary Figure captions)

- **RISK**: true parameters are the session-specific estimates of real participants (shared draws of the joint posterior); one 240-trial session on the real deck and outcome sequences; refit with the single-session model.
- **PIT**: true parameters of real participants (shared draws of the joint posterior); two sessions of a simplified structure (one stimulus per trial type, 60 trials each, random order) with the task's 80% veridical feedback; refit with the joint model. `--task pit_real` uses the real stimulus sequences instead (20 stimuli per session).
- **Two-step**: true parameters drawn independently from the group-level posterior means of the joint fit; two sessions of 200 trials in the task's environment (fixed reward schedule, 70/30 transitions); refit with the joint model (500 synthetic participants in two batches of 300 and 200).

The correlations in `results/recovery_<task>_summary.csv` are the recovery values reported in the Results. `--keep-csv DIR` keeps CmdStan's output files, and `--fit-csv FILE...` skips sampling and extracts the results from such files; true parameters and data are regenerated from `--seed`, so this reproduces a run exactly. In the two-step batch of 300, three of four chains finished and were used (`chains_read_from_files` in the metadata). The two-step joint models have high R-hat only for weakly identified scale parameters of the session-common and session-divergent components, not for the participant-level parameters (R-hat ≤ 1.02); the metadata files record both maxima. Figures are written to `outputs/figures/`.
