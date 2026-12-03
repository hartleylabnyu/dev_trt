# Reproduction guide

## Three levels of reproduction

1. **Rebuild from saved results** (`bash analysis/check_manuscript_values.sh`). Rebuilds the analysis figures and tables from the processed trial data and the saved model fits, recomputes the quantities that do not need Bayesian sampling (conditional model predictions, age interactions, model-comparison totals and recovery correlations), and compares the checked quantities with the manuscript reference values stored in the repository. Add `--cached` to run only the numerical comparison.
2. **Recompute the statistics** (`bash analysis/run_all.sh`). Additionally fits the behavioral mixed models, recomputes the reliability bootstrap intervals and samples the attenuation-correction models.
3. **Refit the models** (`bash analysis/run_all.sh --fits`, optionally `--recovery`). Refits the Bayesian task models and reruns the recovery simulations. This takes many hours; see [Stan refitting](stan_refits.md).

## Trial selection

- Each participant's earliest complete run per session is used; if no run is complete, the longest run is used. `analysis/data_prep/trial_data.py` records the selected runs and exclusions.
- RISK: experimental trials with a recorded choice. PIT: the two experimental blocks, with a missing response coded as No-Go. Two-step: trials with both choices, a recognized transition and a valid reward.
- Exclusions are in `data/exclusions/`. For PIT, participants with Session-1 Go-to-Win accuracy below .55 are excluded from every analysis (151 of 155 retest participants remain). RISK analyses use 159 participants; the two-step models use 141.

## Reliability and age

- `analysis/reliability/compute_reliability.py` computes ICC(C,1) = 2 Cov(x1, x2) / (Var(x1) + Var(x2)) on the posterior means of the joint fit, with 10,000 participant-bootstrap resamples for the intervals, and Spearman correlations.
- Posterior means and standard deviations from the independent single-session fits enter the errors-in-variables attenuation model (`attenuation_correction.py`), which estimates the latent test–retest correlation and its change with age (a Fisher-z slope per standard deviation of age).
- Figure 6 shows this slope together with the session-1 estimate × age interaction in a regression predicting the session-2 estimate; the two have different units.
- Age groups in Figures 3–5 use each participant's Session-1 age: 10 ≤ age < 15, 15 ≤ age < 20, 20 ≤ age < 26. Models use continuous age. `data/analysis_ready/age_study_baseline.csv` lists the age source of each participant.

## Model checks and model comparison

- **Parameter recovery** (Figures S1–S3): synthetic participants are simulated on the task's own structure, refit with the Stan model, and their recovered parameters are compared with the true ones. Figure S2 uses a simplified four-stimulus structure for PIT. Figure S2b repeats the check with the task's real stimulus sequences.
- **Posterior predictive checks** (Figures S4–S6): each participant's trials are replayed with their posterior-mean parameters.
- **Model comparison** (Figure S7): leave-one-subject-out cross-validation of seven RISK, six PIT and five two-step models, fitted by EM in Julia, plus parameter recovery of each model. See the [model-comparison guide](../analysis/model_comparison/README.md).
- **Model recovery** (Figure S8): data simulated from each model are fitted by all candidate models and scored by BIC and AIC. See the [model-recovery guide](../analysis/model_recovery/README.md).

## What is not included

- Raw browser exports and registration records contain personal information and are not distributed; the pipeline starts from the processed trial files. Figure 1 is rebuilt from aggregate age-by-gender counts.
- Figure 2 (task schematics) is composite artwork; the task code and assets are in `tasks/pavlovia/source/`.
- The repository provides posterior summaries. It also provides thinned posterior samples for the RISK and PIT checks that use them.
