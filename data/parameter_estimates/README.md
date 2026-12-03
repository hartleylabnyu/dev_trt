# Saved fits and reliability estimates

Each fit file name gives the task model, a sampling tag and the run timestamp. The tag `samp10k` means four chains with 5,000 warm-up and 10,000 sampling iterations per chain. The scripts use the newest fit that matches a task and tag.

| Task | Joint fit (both sessions) | Single-session fits (session 1, session 2) |
|---|---|---|
| RISK | `20261002_185200` | `20261002_172739`, `20261002_182346` |
| PIT (151 participants) | `20261202_101752` | `20261202_100702`, `20261202_104555` |
| Two-step | `20260920_123825` | `20260919_143846` (both sessions) |

Each task directory holds the posterior summaries, participant maps, sampler diagnostics and metadata of its fits, plus the reliability and attenuation-correction tables. The two-step joint fit uses the `legacy` preprocessing option of `trial_data.py` (see [Stan refitting](../../docs/stan_refits.md)).

`*_posterior_sample_*.tsv.gz` files hold 400 thinned posterior draws (including `lp__`) for the recovery and model-equivalence scripts. Full draw archives are not distributed.

Maximum R-hat of the joint fits: 1.001 (RISK), 1.002 (PIT), 1.011 (two-step). See the [reproduction guide](../../docs/reproduction.md).
