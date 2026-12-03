#!/usr/bin/env bash
# Reproduce the manuscript's results, stage by stage.
#
#   bash analysis/run_all.sh                      # stages 1, 3-7 on the shipped trial-level data
#   bash analysis/run_all.sh --raw-root DIR       # also regenerate the trial-level data from the raw exports (stage 0)
#   bash analysis/run_all.sh --fits               # also run the Stan fits (stage 2; many hours)
#   bash analysis/run_all.sh --registration FILE  # also rebuild the aggregate demographics table from the registration export (not distributed)
#   bash analysis/run_all.sh --recovery           # also run the parameter-recovery simulations (stage 9; about 14 h)
#   STAGES="1 3 4" bash analysis/run_all.sh       # run only the listed stages
#
# Stages
#   0  raw exports -> trial-level files (needs the raw Pavlovia exports, which are not distributed; --raw-root)
#   1  cleaned trial files, sample definition, age tables       analysis/data_prep/trial_data.py
#   2  Stan fits: joint (both sessions) and single-session      analysis/run_production_fits.sh
#   3  reliability: Spearman rho, ICC(C,1), age moderation      analysis/reliability/compute_reliability.py
#   4  attenuation-corrected correlations (+ age moderation)    analysis/reliability/attenuation_correction.py
#   5  behavioral mixed models                                  analysis/model_free/*.R   (about 1 h: RISK full model 20 min, stay model 30 min with TWOSTEP_STAY_CORES=6)
#   6  sample description, Table S1, supplementary tables, Figures 1 and 3-6, S7   analysis/manuscript/{sample_description,supplementary_tables}.py, analysis/figures/
#   7  manuscript numerical comparison                          analysis/manuscript/verify_manuscript_values.py
#   8  Python models vs Stan, posterior predictive checks (S4-S6) analysis/model_checks/run_checks.sh
#   9  parameter recovery (S1-S3; hours; --recovery)            analysis/model_checks/parameter_recovery.py
#
# Stage 2 refits all models with CmdStan (4 chains x 15,000 iterations): roughly 2 h (RISK joint), 17 h (PIT joint)
# and 10 h+ (two-step joint) on a 14-core laptop. The repository ships the summaries of the manuscript fits, so
# stages 3-7 can be run without it.
set -euo pipefail
cd "$(dirname "$0")/.."
export MPLBACKEND=Agg
export MPLCONFIGDIR="$PWD/.mplconfig"
mkdir -p "$MPLCONFIGDIR"

TAG="${TAG:-samp10k}"
TASKS="${TASKS:-risk pit twostep}"
STAGES="${STAGES:-1 3 4 5 6 7 8}"
RAW_ROOT=""
REGISTRATION=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --raw-root) RAW_ROOT="$2"; shift 2 ;;
    --fits) STAGES="$STAGES 2"; shift ;;
    --registration) REGISTRATION="$2"; shift 2 ;;
    --recovery) STAGES="$STAGES 9"; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
if [[ -n "$RAW_ROOT" ]]; then STAGES="0 $STAGES"; fi
has() { [[ " $STAGES " == *" $1 "* ]]; }
log() { echo; echo "=== [$(date +%H:%M:%S)] $* ==="; }

if has 0; then
  log "stage 0: raw exports -> data/behavioral"
  python3 analysis/data_prep/raw_to_trials.py --raw-root "$RAW_ROOT" --out data/behavioral_regenerated
  for t in $TASKS; do python3 analysis/data_prep/verify_trial_files.py --regenerated data/behavioral_regenerated --task "$t"; done
fi

if has 1; then
  log "stage 1: cleaned data, QC and sample tables"
  python3 analysis/data_prep/trial_data.py
fi

if has 2; then
  log "stage 2: Stan fits (tag $TAG)"
  TAG="$TAG" TASKS="$TASKS" bash analysis/run_production_fits.sh
fi

latest() { ls -1t "data/parameter_estimates/$1/"$2 2>/dev/null | head -1; }

if has 3; then
  log "stage 3: reliability"
  for t in $TASKS; do
    case "$t" in
      risk)    stem="rstd_m9_sh_${TAG}" ;;
      pit)     stem="pgng_m3_sh_${TAG}" ;;
      twostep) stem="twostep_freeforget_${TAG}" ;;
    esac
    summ="$(latest "$t" "${stem}_summary_*.tsv")"; subj="${summ/_summary_/_subjects_}"; subj="${subj%.tsv}.csv"
    python3 analysis/reliability/compute_reliability.py --task "$t" --summary "$summ" --subjects "$subj"
  done
fi

# single-session fits that were shipped from the manuscript run carry the tag "<TAG>_cached"; fresh fits carry "<TAG>"
att_tag() {
  if ls data/parameter_estimates/$1/*indep_s1_${TAG}_summary_*.tsv >/dev/null 2>&1; then echo "$TAG"; else echo "${TAG}_cached"; fi
}

if has 4; then
  log "stage 4: attenuation-corrected correlations"
  for t in $TASKS; do
    tag="$(att_tag "$t")"
    python3 analysis/reliability/attenuation_correction.py --task "$t" --tag "$tag"
    python3 analysis/reliability/attenuation_correction.py --task "$t" --tag "$tag" --age
  done
fi

if has 5; then
  log "stage 5: behavioral models"
  Rscript analysis/model_free/run_risk_full_model.R
  Rscript analysis/model_free/run_risk_probability_session_model.R
  Rscript analysis/model_free/run_pit_action_exposure_logit.R
  Rscript analysis/model_free/run_pit_pav_bias_session_model.R
  TWOSTEP_STAY_CORES="${TWOSTEP_STAY_CORES:-6}" Rscript analysis/model_free/run_twostep_stay_model.R
fi

if has 6; then
  log "stage 6: sample description, Table S1 and supplementary tables"
  python3 analysis/data_prep/exclusion_rule_check.py
  if [[ -n "$REGISTRATION" ]]; then python3 analysis/data_prep/export_demographics.py --registration "$REGISTRATION"; fi
  python3 analysis/manuscript/sample_description.py
  python3 analysis/manuscript/supplementary_tables.py
  python3 analysis/figures/plot_figure1_demographics.py
  Rscript analysis/figures/save_risk_ab_from_model_free.R        # Figure 3
  Rscript analysis/figures/plot_pit_figure4_ab_revised.R         # Figure 4
  Rscript analysis/figures/plot_twostep_figure5_ab_revised.R     # Figure 5
  python3 analysis/figures/plot_figure6_reliability_age.py "$PWD" outputs/figures # Figure 6
  python3 analysis/model_comparison/build_figureS7.py            # Supplementary Figure S7
  python3 analysis/model_recovery/plot_figureS8.py               # Supplementary Figure S8
fi

if has 7; then
  log "stage 7: manuscript regression check"
  python3 analysis/manuscript/verify_manuscript_values.py
fi
if has 8; then
  log "stage 8: model checks (Python models vs Stan, posterior predictive checks)"
  bash analysis/model_checks/run_checks.sh
fi

if has 9; then
  log "stage 9: parameter recovery (Supplementary Figures S1-S3)"
  python3 analysis/model_checks/parameter_recovery.py --task risk --n 500 --iter-warmup 1000 --iter-sampling 1000
  # the Pavlovian bias joint model is slow: two independent batches of 250 synthetic participants, run side by side and pooled
  python3 analysis/model_checks/parameter_recovery.py --task pit --n 250 --iter-warmup 500 --iter-sampling 500 --seed 20261101 --tag b1 &
  recovery_pid1=$!
  python3 analysis/model_checks/parameter_recovery.py --task pit --n 250 --iter-warmup 500 --iter-sampling 500 --seed 20261102 --tag b2 &
  recovery_pid2=$!
  # Wait for each recovery process; bare wait can hide a failed child.
  recovery_failed=0
  wait "$recovery_pid1" || recovery_failed=1
  wait "$recovery_pid2" || recovery_failed=1
  if [[ "$recovery_failed" -ne 0 ]]; then exit 1; fi
  python3 analysis/model_checks/parameter_recovery.py --task pit --combine b1 b2
  # the same on the task's real stimulus sequences (Supplementary Figure S2b; slower: about 3.5 h)
  python3 analysis/model_checks/parameter_recovery.py --task pit_real --n 250 --iter-warmup 500 --iter-sampling 500 --seed 20261101 --tag b1 &
  recovery_pid1=$!
  python3 analysis/model_checks/parameter_recovery.py --task pit_real --n 250 --iter-warmup 500 --iter-sampling 500 --seed 20261102 --tag b2 &
  recovery_pid2=$!
  # Wait for each recovery process; bare wait can hide a failed child.
  recovery_failed=0
  wait "$recovery_pid1" || recovery_failed=1
  wait "$recovery_pid2" || recovery_failed=1
  if [[ "$recovery_failed" -ne 0 ]]; then exit 1; fi
  python3 analysis/model_checks/parameter_recovery.py --task pit_real --combine b1 b2
  python3 analysis/model_checks/pit_recovery_sensitivity.py       # recovery vs task structure, generating population and feedback (about 40 min)
  # the two-step joint model is the slowest: two independent batches of 300 and 200 synthetic participants, run side by side (6-9 h)
  python3 analysis/model_checks/parameter_recovery.py --task twostep --n 300 --iter-warmup 1000 --iter-sampling 500 --adapt-delta 0.95 --max-treedepth 10 --seed 20261101 --tag b1 &
  recovery_pid1=$!
  python3 analysis/model_checks/parameter_recovery.py --task twostep --n 200 --iter-warmup 1000 --iter-sampling 500 --adapt-delta 0.95 --max-treedepth 10 --seed 20261102 --tag b2 &
  recovery_pid2=$!
  # Wait for each recovery process; bare wait can hide a failed child.
  recovery_failed=0
  wait "$recovery_pid1" || recovery_failed=1
  wait "$recovery_pid2" || recovery_failed=1
  if [[ "$recovery_failed" -ne 0 ]]; then exit 1; fi
  python3 analysis/model_checks/parameter_recovery.py --task twostep --combine b1 b2
fi
echo; echo "Done."
