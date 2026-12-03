# Age-group plots use the first risk-task session as the common study baseline.
# Continuous-age fitted models retain their task-specific ages. This helper
# determines display groups without changing fitted model inputs.
study_baseline_age <- function(participants) {
  ages <- read.csv(file.path(DATA_DIR, "analysis_ready", "age_study_baseline.csv"))
  stopifnot(!anyDuplicated(ages$participant))
  result <- ages$age[match(as.character(participants), as.character(ages$participant))]
  missing <- unique(participants[is.na(result)])
  if (length(missing)) {
    stop(paste("First-risk study-baseline age is unresolved for participant(s):", paste(missing, collapse = ", ")),
         call. = FALSE)
  }
  stopifnot(all(is.finite(result)), all(result >= 10 & result < 26))
  result
}
