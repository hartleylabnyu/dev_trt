#!/usr/bin/env Rscript
##
## RISK task, Figure 3B: mean_choice ~ z_age * probability * session + (1 | participantId)
## on participant x probability x session mean proportions of risky choices
## (Supplementary Table S4) and the session contrasts within each probability (Supplementary Table S5).
##
## Sample: the 159 participants of the analysed sample (the 161 of the retest pool without the two participants of
## data/exclusions/trt_excluded_participants.csv), using all runs of the task (data/behavioral/risk/), as in Supplementary
## Tables S2-S3.
##
## Outputs (analysis/model_free/): risk_probability_session_model_results.txt
##                                 risk_probability_session_model_anova.csv   (S4)
##                                 risk_probability_session_posthoc.csv       (S5)

suppressPackageStartupMessages({
  library(tidyverse)
  library(afex)
  library(emmeans)
  library(lme4)
  library(rprojroot)
})
REPO_ROOT <- rprojroot::find_root(rprojroot::is_git_root)
source(file.path(REPO_ROOT, "config.R"))

out_dir <- file.path(REPO_ROOT, "analysis", "model_free")
sink(file.path(out_dir, "risk_probability_session_model_results.txt"), split = TRUE)

s1 <- read.csv(file.path(DATA_DIR, "behavioral", "risk", "s1", "data.csv")) %>% mutate(session = "session_1")
s2 <- read.csv(file.path(DATA_DIR, "behavioral", "risk", "s2", "data.csv")) %>% mutate(session = "session_2")
excluded <- read.csv(file.path(EXCLUSIONS_DIR, "trt_excluded_participants.csv")) %>% filter(task == "risk") %>% pull(participant)
both <- setdiff(intersect(unique(s1$subject), unique(s2$subject)), excluded)
d <- bind_rows(s1, s2) %>%
  filter(subject %in% both, !is.na(choice), block > 0) %>%
  mutate(
    participantId = as.character(subject),
    probability = factor(probability, levels = c(0.2, 0.5, 0.8), labels = c("0.2", "0.5", "0.8")),
    session = factor(session, levels = c("session_1", "session_2"))
  ) %>%
  group_by(participantId, probability, age, session) %>%
  summarise(mean_choice = mean(choice), .groups = "drop") %>%
  mutate(z_age = as.numeric(scale(age)))

cat("RISK Figure 3B model: N participants", n_distinct(d$participantId), "| rows", nrow(d), "\n\n")
m <- mixed(
  mean_choice ~ z_age * probability * session + (1 | participantId),
  data = d,
  control = lmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 1e6)),
  method = "KR",
  expand_re = TRUE
)
print(nice(m))
tab <- as.data.frame(anova(m))
tab$Effect <- rownames(tab)
write.csv(tab %>% transmute(Effect, df1 = `num Df`, df2 = `den Df`, F = `F`, p = `Pr(>F)`),
          file.path(out_dir, "risk_probability_session_model_anova.csv"), row.names = FALSE)

emm <- emmeans(m, ~ session | probability, adjust = "none")
ph <- summary(contrast(emm, method = "pairwise"), infer = TRUE)
print(ph)
write.csv(as.data.frame(ph), file.path(out_dir, "risk_probability_session_posthoc.csv"), row.names = FALSE)
sink()
