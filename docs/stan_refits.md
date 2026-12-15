# Refitting Bayesian task models

Install the pinned Python requirements and CmdStan 2.39.0 before refitting. Rebuilding the figures and tables from the saved fits does not need new fits.

| Task | Joint model | Independent-session model |
|---|---|---|
| RISK | `models/stan/risk/rstd_m9_sh.stan` | `models/stan/risk/rstd_m9.stan` |
| PIT | `models/stan/pit/pgng_m3_sh.stan` | `models/stan/pit/pgng_m3.stan` |
| Two-step | `models/stan/twostep/two_step_free_forgetting_nc.stan` | `models/stan/twostep/two_step_free_forgetting_single_session.stan` |

```bash
python3 analysis/data_prep/trial_data.py
python3 analysis/stan_fitting/fit_models.py --task risk --tag samp10k
python3 analysis/stan_fitting/fit_models.py --task risk --session 1 --tag samp10k
python3 analysis/stan_fitting/fit_models.py --task risk --session 2 --tag samp10k
```

Use `--task pit` or `--task twostep` for the other tasks. For the two-step task, `--twostep-rule legacy` selects the trial selection used for the saved joint fit (it omits the first nine Session-2 trials).

Settings: four chains, 5,000 warm-up and 10,000 sampling iterations per chain. Each fit writes its summary, participant map, metadata, diagnostics and a thinned posterior sample. Check the diagnostics before using new estimates, and rerun the reliability, attenuation-correction and model-check steps afterwards.

## Other models of the model comparison

The models compared in Figure S7 (seven RISK, six PIT and five two-step models) each have a single-session Stan file in `models/stan/<task>/`; `models/stan/README.md` lists them. Fit one with `--model` (and `--session`), for example:

```bash
python3 analysis/stan_fitting/fit_models.py --task risk --session 1 --model rstd_m6 --tag samp10k
python3 analysis/stan_fitting/fit_models.py --task pit --session 1 --model pgng_m5 --tag samp10k
python3 analysis/stan_fitting/fit_models.py --task twostep --session 1 --model two_step_free_lambda_single_session --tag samp10k
```

The saved comparison (`analysis/model_comparison/`) was computed with the Julia fits, and the repository contains no MCMC fits of these models. `analysis/model_comparison/verify_stan_models.py` checks that each Stan file has the likelihood of the compared model.
