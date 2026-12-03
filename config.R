REPO_ROOT <- tryCatch(
  rprojroot::find_root(rprojroot::is_git_root),
  error = function(e) {
    if (exists("REPO_ROOT") && nzchar(REPO_ROOT)) return(REPO_ROOT)
    getwd()
  }
)

DATA_DIR <- file.path(REPO_ROOT, "data")

# Trial-level behavioral data (one run per participant and session) written by
#   python analysis/data_prep/trial_data.py
# from the files in data/behavioral/ (all runs, rebuilt from the raw exports by analysis/data_prep/raw_to_trials.py).
CLEAN_BEHAVIORAL_DIR <- file.path(DATA_DIR, "analysis_ready", "behavioral")
RISK_BEHAVIORAL_S1 <- file.path(CLEAN_BEHAVIORAL_DIR, "risk", "s1", "data.csv")
RISK_BEHAVIORAL_S2 <- file.path(CLEAN_BEHAVIORAL_DIR, "risk", "s2", "data.csv")
PIT_BEHAVIORAL_S1  <- file.path(CLEAN_BEHAVIORAL_DIR, "pit", "s1", "pgng.csv")
PIT_BEHAVIORAL_S2  <- file.path(CLEAN_BEHAVIORAL_DIR, "pit", "s2", "pgng.csv")
TWOSTEP_BEHAVIORAL_S1 <- file.path(CLEAN_BEHAVIORAL_DIR, "twostep", "s1", "twostep_trials.csv")
TWOSTEP_BEHAVIORAL_S2 <- file.path(CLEAN_BEHAVIORAL_DIR, "twostep", "s2", "twostep_trials.csv")
if (!file.exists(RISK_BEHAVIORAL_S1)) {
  stop("Cleaned trial data not found. Run: python analysis/data_prep/trial_data.py", call. = FALSE)
}

# Exclusions: participants left out of the analyses (trt_excluded_participants.csv) and the first-session
# screening list of the discovery sample (reject_rt_TS.csv, column missed_rt_2_gt_10; 7 of the 141 two-step participants).
EXCLUSIONS_DIR           <- file.path(DATA_DIR, "exclusions")
# Pavlovian bias scores: participants whose Go-to-Win accuracy in session 1 is below this proportion are left out.
PIT_GW_ACCURACY_CUTOFF   <- 0.55
PIT_GW_EXCLUSION_MIN_ACC <- PIT_GW_ACCURACY_CUTOFF
# Two-step stay model (Figure 5, Table S10): leave out the 7 participants of the screening list? FALSE (the default) = no: the stay
# model uses the 141 participants of the Stan fits. TWOSTEP_STAY_EXCLUDE_SCREENED=1 gives the 134 of the earlier analysis.
TWOSTEP_STAY_EXCLUDE_SCREENED <- identical(Sys.getenv("TWOSTEP_STAY_EXCLUDE_SCREENED", "0"), "1")

FIGURES_DIR <- file.path(REPO_ROOT, "outputs", "figures")
dir.create(FIGURES_DIR, recursive = TRUE, showWarnings = FALSE)
