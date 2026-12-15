# Result-to-code map

Paths are relative to the repository root. Rebuilding uses the processed trials and saved results in `data/`; refitting regenerates the model estimates.

| Result | Producing code | Principal output or mode |
|---|---|---|
| Sample flow, run selection, exclusions | `analysis/data_prep/trial_data.py`, `exclusion_rule_check.py` | `data/analysis_ready/` sample and QC tables |
| Demographic counts | `analysis/data_prep/export_demographics.py` | Distributed aggregate tables; original registration input restricted |
| Figure 1 | `analysis/figures/plot_figure1_demographics.py` | `figure1_age_gender.*` from aggregate counts |
| Figure 2 | `tasks/pavlovia/source/` | Task code and assets (schematic artwork not generated) |
| Table S1 and age summaries | `analysis/manuscript/sample_description.py` | Retest intervals, sample flow and age tables |
| Figure 3 | `analysis/figures/save_risk_ab_from_model_free.R` | `risk_exposure_session_by_age_AB.*` |
| RISK Results, Tables S2–S3 | `analysis/model_free/run_risk_full_model.R` | Full mixed-model refit; saved ANOVA/post hoc tables distributed |
| Tables S4–S5 | `analysis/model_free/run_risk_probability_session_model.R` | Participant-mean mixed-model refit |
| Figure 4 | `analysis/figures/plot_pit_figure4_ab_revised.R` | `pit_figure4_ab_revised.*` |
| PIT Go Results, Tables S6–S8 | `analysis/model_free/run_pit_action_exposure_logit.R` | Logistic mixed-model refit |
| PIT bias Results, Table S9 | `analysis/model_free/run_pit_pav_bias_session_model.R` | Bias-score mixed-model refit |
| Figure 5 | `analysis/figures/plot_twostep_figure5_ab_revised.R` | `twostep_figure5_ab_spaghetti_b.*`, with paired participant estimates in panel B |
| Two-step Results, Table S10 | `analysis/model_free/run_twostep_stay_model.R` | Full mixed-model and likelihood-ratio refits |
| Supplementary Tables S2–S10 | `analysis/manuscript/supplementary_tables.py` | Table reconstruction from saved model outputs |
| Model definitions/priors, Tables S11–S13 | `models/stan/` | Model source |
| Joint and independent-session fits | `analysis/stan_fitting/fit_models.py` | Bayesian refitting with CmdStan |
| ICC, Spearman and age interactions | `analysis/reliability/compute_reliability.py` | Joint-summary recomputation |
| Attenuation correction | `analysis/reliability/attenuation_correction.py` | Errors-in-variables Bayesian fitting |
| Figure 6 | `analysis/figures/plot_figure6_reliability_age.py` | Saved estimates and recomputed OLS interactions |
| Figures S1–S3, including S2b | `analysis/model_checks/parameter_recovery.py` | Saved recovery plots or new simulations/refitting |
| Figures S4–S6 | `analysis/model_checks/posterior_predictive_checks.py` | Conditional model replay |
| Figure S7 | `analysis/model_comparison/build_figureS7.py` | Saved model-family scores and recovery estimates |
| Stan files of the compared models | `analysis/model_comparison/verify_stan_models.py` | Likelihood check against the Julia models; files in `models/stan/` |
| Figure S8 | `analysis/model_recovery/plot_figureS8.py` | Saved model-recovery scores (`analysis/model_recovery/results/`) |
| Numerical comparison | `analysis/manuscript/verify_manuscript_values.py` | `outputs/manuscript_value_checks.*` |
