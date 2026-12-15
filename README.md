# Reliability of a reinforcement-learning task battery across development

Code, data and results for Goldway et al., *Reliability of a reinforcement-learning task battery across development*.

The battery has three tasks, administered across two sessions to children, adolescents and adults:

| Task | Measures | Model |
|---|---|---|
| RISK | Learning from outcomes that confirm or disconfirm a choice | `models/stan/risk/` |
| PIT | Pavlovian bias in a Go/No-Go task | `models/stan/pit/` |
| Two-step | Model-based vs. model-free control | `models/stan/twostep/` |

This repository lets you rebuild the main analysis from trial-level data: behavioral models, Bayesian model fits, test–retest reliability (ICC, Spearman, attenuation-corrected correlations, age moderation), model checks, analysis figures, and numerical tables. Figure 2 is a task schematic.

## Quick start

1. Install Python 3.13 and the pinned packages (`pip install -r requirements.txt`), and R 4.4 and its packages (`renv::restore()`). Install CmdStan 2.39 if you plan to refit the models.
2. From the repository root, rebuild the figures and tables and compare them with the reported values:

```bash
bash analysis/check_manuscript_values.sh
```

This uses the processed trial data and the saved model fits in `data/`, and writes figures to `outputs/figures/` and the comparison to `outputs/`. It does not refit the Bayesian models.

## The analysis, step by step

| Step | What it does | Code |
|---|---|---|
| 1 | Select runs, apply exclusions, build analysis-ready trial files and age tables | `analysis/data_prep/` |
| 2 | Behavioral (model-free) mixed models of choice by age, session and condition | `analysis/model_free/` |
| 3 | Fit the Stan models to both sessions jointly and to each session alone | `analysis/stan_fitting/`, `models/stan/` |
| 4 | Test–retest reliability and age moderation; errors-in-variables attenuation correction | `analysis/reliability/` |
| 5 | Parameter recovery and posterior predictive checks | `analysis/model_checks/` |
| 6 | Model comparison (cross-validation) and model recovery | `analysis/model_comparison/`, `analysis/model_recovery/` |
| 7 | Figures, supplementary tables and a numerical comparison with the manuscript | `analysis/figures/`, `analysis/manuscript/` |

`bash analysis/run_all.sh` runs steps 1, 2 and 4–7 on the saved fits; add `--fits` to refit the Bayesian models (step 3, many hours) and `--recovery` to rerun the recovery simulations. The [result-to-code map](docs/results_map.md) lists which script produces each figure and table; the [reproduction guide](docs/reproduction.md) explains the methods in more detail, and [Stan refitting](docs/stan_refits.md) shows how to refit the models.

## Data and samples

| Task | Retest participants | Analyzed (models and reliability) |
|---|---:|---:|
| RISK | 161 | 159 |
| PIT | 155 | 151 |
| Two-step | 141 | 141 |

The task samples include 183 unique participants, aged 10–25. Demographic summaries and Figure 1 describe these 183 participants. Exclusions are listed in `data/exclusions/`. Participants are identified by pseudonymous numbers. Raw browser exports and registration records (names, dates of birth, contact details) are not part of the repository. See the [data guide](data/README.md).

## Layout

| Directory | Contents |
|---|---|
| `tasks/pavlovia/source/` | Task code (PsychoJS / jsPsych) |
| `data/` | Processed trial data, exclusions and saved model fits |
| `models/stan/` | Stan models: the reported models and the other models of the model comparison ([list](models/stan/README.md)) |
| `analysis/` | Analysis code, by step above |
| `outputs/` | Generated figures and checks |
| `docs/` | Reproduction guide, result-to-code map, refitting instructions |

## License

See `LICENSE`. Third-party components keep their original licenses.
