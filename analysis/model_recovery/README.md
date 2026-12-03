# Model recovery (Figure S8)

```bash
python3 analysis/model_recovery/plot_figureS8.py
```

Rebuilds `outputs/figures/figure_s8_model_recovery.{png,pdf,svg}` and `results/recovery_bic_aic_mean_gaps.csv` from the saved scores in `results/`. It does not refit the models.

## Design

For each candidate model (seven RISK, six PIT, five two-step models), 30 datasets were simulated from each participant's Session-1 parameter estimates on the original task design (540 datasets in total). Every candidate model of the task was then fitted to each simulated dataset by participant-level maximum likelihood (three starts per participant, same optimizer for all models). A participant's BIC is `2·NLL + k·log(T)` (k free parameters, T trials) and a dataset's score is the sum over participants (AIC likewise). A dataset is *unresolved* if any candidate fit failed the acceptance checks; 532 of 540 datasets are resolved. The Pavlovian bias scores are summed over the 151 analyzed participants.

## Files

| File | Contents |
|---|---|
| `results/criteria_scores.csv` | Summed BIC and AIC of every candidate for every resolved dataset |
| `results/cohort_outcomes.csv` | Status and BIC-selected model of each of the 540 datasets |
| `results/model_recovery_rates_bic_aic.csv` | Recovery rate of each generating model under BIC and AIC |
| `results/recovery_bic_aic_mean_gaps.csv` | Mean per-participant BIC and AIC gap to the best candidate (written by the plot script) |
| `plot_figureS8.py` | Figure script |
| `sources/model_definitions.jl` | Julia likelihoods and parameter transforms of the 18 models |
| `sources/fit_ml.jl` | Julia maximum-likelihood fitter and acceptance checks |

The two Julia files are the code that produced the reported fits. Rerunning the 3,300 fits needs a compute cluster and the simulated datasets, which are not distributed. The selected models are RISK m9, PIT M3 and two-step TS-freedecay.
