# Model comparison and parameter recovery (Figure S7)

```bash
bash analysis/model_comparison/check.sh
```

Rebuilds `outputs/figures/figureS7_model_comparison.{csv,png,pdf}` and its caption from the saved cross-validation and recovery results in `inputs/`. It does not refit the models.

## Models

Seven RISK models (`m1, m2, m3, m6, m7, m8, m9`), six PIT models (`M1`–`M6`) and five two-step models (`TS-MF, TS-fixlam, TS-freelam, TS-splitrate, TS-freedecay`). The selected models are RISK m9, PIT M3 and two-step TS-freedecay. Samples: 159 RISK, 151 PIT, 141 two-step participants (`expected_subjects.csv`).

## What is computed

- **Cross-validation**: leave-one-subject-out; each model's score is the sum of held-out negative log-likelihoods (lower is better). Differences are relative to the best model of each task; error bars are `std(model score − best score, ddof=1) × sqrt(N)` over participants.
- **Parameter recovery**: Pearson r between the generating parameters and the parameters recovered after simulating and refitting.

## Files

| Path | Contents |
|---|---|
| `inputs/` | Subject-wise cross-validation scores and fitted/recovered parameters, per task and model |
| `reference_figureS7_model_comparison.csv` | The reported Figure S7 values; `check.sh` requires the rebuilt table to match it |
| `source_provenance.csv` | Checksums of the input files |
| `julia_sources/` | The Julia (EM) scripts that produced the inputs |
| `verify_stan_models.py` | Checks that the Stan file of every compared model (`models/stan/`) has the same likelihood as the Julia model |

## Julia scripts

| Results | Scripts |
|---|---|
| RISK family | `risk_family_clean.jl` |
| PIT cross-validation | `pit_genuine_loocv.jl` |
| PIT fitting | `fit_pit_m1m2_em.jl`, `fit_pit_family_em.jl`, `fit_pit_m4classic_em.jl` |
| PIT recovery | `recover_m1m2_em.jl`, `recover_m4_em.jl`, `pit_recovery_m3_m5_m6.jl` |
| Two-step cross-validation | `twostep_genuine_loocv.jl`, `twostep_extended_em.jl`, `twostep_choice_em.jl` |
| Two-step recovery | `twostep_fixlam_recovery.jl`, `twostep_all_recovery.jl` |
| Two-step free-forgetting model | `twostep_freedecay.jl` |

Rerunning them requires Julia and the trial and fitted-parameter tables named in each script.

## Stan versions of the compared models

`models/stan/` holds a Stan file for each of the 18 models (see `models/stan/README.md` for the file names). The cross-validation itself used the Julia fits, not these files. To check that the Stan files are the models that were compared:

```bash
python3 analysis/model_comparison/verify_stan_models.py            # needs CmdStan; compiles 18 models, about 4 minutes
```

For random parameter values it compares CmdStan's log density with an independent Python implementation of each Julia likelihood on session-1 trials of six participants (differences between parameter sets must agree to 1e-6). If CmdStan cannot compile on your system after an operating-system update, add `--no-pch`.
