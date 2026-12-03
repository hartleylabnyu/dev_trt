#!/usr/bin/env bash
# Model checks that need no long computation: Python models vs Stan (lp__) and the posterior predictive checks (Supplementary
# Figures S4-S6). Parameter recovery (S1-S3) is run separately, see analysis/model_checks/README.md.
#
#   bash analysis/model_checks/run_checks.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
TAG="${TAG:-samp10k}"
PE=data/parameter_estimates
OUT=analysis/model_checks/results
mkdir -p "$OUT"
latest() { ls -1t "$PE/$1/"$2 2>/dev/null | head -1 || true; }   # empty when there is no such file (pipefail would otherwise abort)

{
  echo "Python models vs CmdStan lp__ (difference between the Python log posterior and lp__ must be the same constant in every draw)"
  V="python3 analysis/model_checks/verify_models_against_stan.py"
  $V --task risk --posterior-sample "$(latest risk "rstd_m9_sh_${TAG}_posterior_sample_*.tsv.gz")" | tail -1
  for s in 1 2; do
    $V --task risk --session $s --posterior-sample "$(latest risk "rstd_m9_indep_s${s}_${TAG}_posterior_sample_*.tsv.gz")" | tail -1
    $V --task pit --session $s --posterior-sample "$(latest pit "pgng_m3_indep_s${s}_${TAG}_posterior_sample_*.tsv.gz")" | tail -1
  done
  joint="$(latest pit "pgng_m3_sh_${TAG}_posterior_sample_*.tsv.gz")"
  if [[ -n "$joint" ]]; then $V --task pit --posterior-sample "$joint" | tail -1; else $V --task pit --smoke-fit 15 | tail -1; fi
  $V --task twostep --smoke-fit 20 | tail -1     # the shipped two-step joint fit has no posterior sample: refit 20 participants briefly
} | tee "$OUT/verification_against_stan.txt"

python3 analysis/model_checks/posterior_predictive_checks.py --task all
