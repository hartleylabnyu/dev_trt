# Stan models

All behavioral models of the manuscript, the ones reported and the ones they were compared with (Figure S7). Participant-level parameters are drawn from a population distribution (non-centered, hierarchical across participants).

## Model comparison: every model, by task

The labels are those of Figure S7. "Selected" marks the model reported in the manuscript. The comparison models are written for one session at a time (`--session 1` or `2` in `analysis/stan_fitting/fit_models.py`); the selected models also have a joint two-session version (below).

### RISK (`risk/`)

An outcome-learning model of the risky card. `b1` is the inverse temperature (× 10), the learning rates and `q0` are probit-transformed (`Phi_approx`). `q0` is the initial value of the risky card (0.5 when not fitted).

| Label | Parameters | File | |
|---|---|---|---|
| m1 | b1, a1 | `rstd_m1.stan` | |
| m2 | b1, a1 (rewarded), a2 (unrewarded) | `rstd_m2.stan` | |
| m3 | b1, a1, a2, q0 | `rstd_m3.stan` | |
| m6 | b1, a1–a4 (choice × outcome) | `rstd_m6.stan` | |
| m7 | b1, a_conf, a_disc | `rstd_m7.stan` | |
| m8 | b1, a1–a4, q0 | `rstd_m8.stan` | |
| m9 | b1, a_conf, a_disc, q0 | `rstd_m9.stan` | selected |

### PIT (`pit/`)

Go/No-Go Q-learning with a valence-specific go bias. `b1`, `b2` are inverse temperatures (× 10; `b2` for negative valence), `tau`, `b3`, `b4` go biases (× 5; `b3` gain, `b4` loss context), the learning rates `a1`, `a2` are probit-transformed (`a2` for negative valence).

| Label | Parameters | File | |
|---|---|---|---|
| M1 | b1, a1 | `pgng_m1.stan` | |
| M2 | b1, tau, a1 | `pgng_m2.stan` | |
| M3 | b1, b3, b4, a1 | `pgng_m3.stan` | selected |
| M4 | b1, b2, b3, b4, a1 | `pgng_m4.stan` | |
| M5 | b1, b3, b4, a1, a2 | `pgng_m5.stan` | |
| M6 | b1, b2, b3, b4, a1, a2 | `pgng_m6.stan` | |

### Two-step (`twostep/`)

Model-based / model-free hybrid fitted to the choices of both stages: model-based weight `beta1m`, model-free weight `beta1t`, second-stage inverse temperature `beta2`, stickiness `betac`, learning rate `alpha1`.

| Label | Parameters | File | |
|---|---|---|---|
| TS-MF | alpha1, beta1t, beta2, betac (no model-based term) | `two_step_mf_single_session.stan` | |
| TS-fixlam | alpha1, beta1m, beta1t, beta2, betac (forgetting = alpha1) | `two_step_fixed_lambda_single_session.stan` | |
| TS-freelam | TS-fixlam + eligibility trace lambda | `two_step_free_lambda_single_session.stan` | |
| TS-splitrate | TS-fixlam with separate stage-2 rate alpha2 | `two_step_split_rate_single_session.stan` | |
| TS-freedecay | TS-fixlam with a free forgetting rate | `two_step_free_forgetting_single_session.stan` | selected |

## Other files

| File | Use |
|---|---|
| `risk/rstd_m9_sh.stan`, `pit/pgng_m3_sh.stan`, `twostep/two_step_free_forgetting_nc.stan` | Joint two-session versions of the selected models (session-common and session-specific components); the reliability, ICC and age analyses use these |
| `pit/pgng_m3_sh_one.stan` | One participant of the joint PIT model with fixed group-level parameters, used by the recovery sensitivity analysis |
| `reliability/` | Errors-in-variables correlation models for the attenuation-corrected test–retest correlation |

## Notes

- **What was compared.** The leave-one-subject-out cross-validation of Figure S7 was run with an expectation–maximization fit in Julia (`analysis/model_comparison/julia_sources/`). The single-session files here define the same models for MCMC. They were not used for the saved comparison, and no MCMC fits of the non-selected models are shipped. `analysis/model_comparison/verify_stan_models.py` compiles every file and shows that its log density equals that of an independent Python implementation of the Julia likelihood (differences below 1e-10 on log densities of several hundred to several thousand).
- **Probit link.** The Stan files of RISK and PIT use Stan's `Phi_approx`, the Julia files the exact normal CDF (largest difference 2e-4). The two-step files use the exact `Phi` in both.
- **Priors.** Within a task all models share the priors of the selected model, so that models differ only in their structure. The Julia fits estimate the population distribution by expectation–maximization and place no hyperprior on it, so cross-validation scores from them and MCMC posteriors from these files are not interchangeable.
- **Selected models were not edited for the release.** `rstd_m9*.stan`, `pgng_m3*.stan` and the two-step free-forgetting files are the files that produced the saved fits in `data/parameter_estimates/`, whose metadata record their SHA-256. The comparison files follow the same layout and the same variable names.
- **Refitting.** `python analysis/stan_fitting/fit_models.py --task risk --session 1 --model rstd_m6` fits any comparison model (see `docs/stan_refits.md`). CmdStan 2.39 is required.
