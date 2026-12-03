#!/usr/bin/env bash
# Production Stan fits for the manuscript, run locally with a job queue.
#
# Every fit uses 4 chains with 5,000 warmup and 10,000 post-warmup iterations per chain
# (analysis/stan_fitting/fit_models.py defaults), so each job keeps 4 cores busy.
#   joint (both sessions)  -> Spearman rho, ICC(C,1), age moderation
#   single session 1 / 2   -> attenuation-corrected correlation
#
# Usage (from the repository root):
#   bash analysis/run_production_fits.sh                 # RISK and PIT
#   TASKS="risk pit twostep" JOBS=3 bash analysis/run_production_fits.sh
#
# Wall time on a 14-core laptop: roughly 8-12 h for RISK + PIT, longer with two-step
# (two-step's joint fit alone took ~9 h). Fit summaries are written to
# data/parameter_estimates/<task>/ and logs to logs/. Posterior draws are not saved.
set -euo pipefail
cd "$(dirname "$0")/.."

TAG="${TAG:-samp10k}"
TASKS="${TASKS:-risk pit}"
JOBS="${JOBS:-3}"
mkdir -p logs

run() {  # run <log-name> <args...>
  local name="$1"; shift
  echo "[$(date +%H:%M:%S)] start ${name}"
  python3 analysis/stan_fitting/fit_models.py "$@" --tag "$TAG" > "logs/${name}.log" 2>&1 \
    && echo "[$(date +%H:%M:%S)] done  ${name}" \
    || echo "[$(date +%H:%M:%S)] FAILED ${name} (see logs/${name}.log)"
}
export -f run
export TAG

# Longest jobs first so the queue stays full.
for t in ${TASKS}; do
  printf '%s\n' "${t}_joint --task ${t}"
done > logs/.queue
for t in ${TASKS}; do
  printf '%s\n' "${t}_s1 --task ${t} --session 1"
  printf '%s\n' "${t}_s2 --task ${t} --session 2"
done >> logs/.queue

xargs -P "${JOBS}" -L 1 bash -c 'run "$@"' _ < logs/.queue
echo "All production fits finished."
