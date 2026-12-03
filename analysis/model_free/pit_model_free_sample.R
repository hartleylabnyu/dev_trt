# Common PIT model-free cohort: Session-1 Go-to-Win accuracy >= .55.
# Determine eligibility once from experimental trials, then retain paired sessions.
pit_model_free_ids <- function(s1, s2) {
  both <- intersect(unique(s1$subject), unique(s2$subject))
  gw <- s1 %>% filter(subject %in% both, block %in% c(2, 3),
                     action == "go", valence == "win") %>%
    group_by(subject) %>% summarise(n = n(), correct = sum(as.numeric(accuracy)), .groups = "drop")
  stopifnot(!anyNA(gw$correct), all(gw$n > 0), nrow(gw) == length(both))
  keep <- gw$subject[gw$correct / gw$n >= PIT_GW_EXCLUSION_MIN_ACC - 1e-8]
  # The four participants below the criterion are already listed in data/exclusions/trt_excluded_participants.csv,
  # so every retained participant must pass the rule.
  stopifnot(length(both) == 151L, length(keep) == 151L)
  keep
}

# Match the conditional bias score used by the statistical model.
pit_bias_scores <- function(d) {
  d %>% group_by(subject, session) %>%
    summarise(n_go = sum(choice == 1), n_nogo = sum(choice == 0),
              go_win = sum(choice == 1 & valence == "win"),
              nogo_loss = sum(choice == 0 & valence == "lose"), .groups = "drop") %>%
    mutate(rew_inv = if_else(n_go > 0, go_win / n_go, NA_real_),
           pun_supp = if_else(n_nogo > 0, nogo_loss / n_nogo, NA_real_),
           pav_bias = rowMeans(cbind(rew_inv, pun_supp), na.rm = TRUE))
}
