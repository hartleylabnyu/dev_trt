#!/usr/bin/env bash
# Compares the values reported in the manuscript with the values recomputed from the distributed data and saved fits.
# Never compiles or samples Stan.
set -euo pipefail
cd "$(dirname "$0")/.."
export MPLBACKEND=Agg
export MPLCONFIGDIR="$PWD/.mplconfig"
mkdir -p "$MPLCONFIGDIR"
if [[ $# -gt 1 || ( $# -eq 1 && "$1" != --cached ) ]]; then
  echo 'Usage: bash analysis/check_manuscript_values.sh [--cached]' >&2; exit 2
fi
python3 analysis/manuscript/verify_manuscript_values.py --self-test
if [[ $# -eq 0 ]]; then
  # This exclusion list is required: the loader otherwise treats its absence as no exclusions.
  test -s data/exclusions/trt_excluded_participants.csv
  python3 analysis/data_prep/trial_data.py
  python3 analysis/data_prep/exclusion_rule_check.py
  python3 analysis/manuscript/sample_description.py
  python3 analysis/manuscript/supplementary_tables.py
  python3 analysis/figures/plot_figure1_demographics.py
  Rscript analysis/figures/save_risk_ab_from_model_free.R
  Rscript analysis/figures/plot_pit_figure4_ab_revised.R
  Rscript analysis/figures/plot_twostep_figure5_ab_revised.R
  python3 analysis/figures/plot_figure6_reliability_age.py "$PWD" outputs/figures
  for task in risk pit pit_real twostep; do
    python3 analysis/model_checks/parameter_recovery.py --task "$task" --figure-only
  done
  python3 analysis/model_checks/posterior_predictive_checks.py --task all
  bash analysis/model_comparison/check.sh
  python3 analysis/model_recovery/plot_figureS8.py
fi
python3 analysis/manuscript/verify_manuscript_values.py
