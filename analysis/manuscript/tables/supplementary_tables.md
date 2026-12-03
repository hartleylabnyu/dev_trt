# Supplementary tables regenerated from the pipeline outputs

## S2_risk_full_model

| Effect | df | Stat | Value | p-value |
|---|---|---|---|---|
| z_age | 1, 157.82 | F | 2.12 | .148 |
| probability | 2, 156.95 | F | 450.56 | <.001 |
| session | 1, 157.03 | F | 1.05 | .306 |
| exposure_z | 1, 156.98 | F | 18.68 | <.001 |
| z_age:probability | 2, 159.26 | F | 1.40 | .249 |
| z_age:session | 1, 157.05 | F | 4.04 | .046 |
| probability:session | 2, 14151.04 | F | 37.07 | <.001 |
| z_age:exposure_z | 1, 158.07 | F | 3.62 | .059 |
| probability:exposure_z | 2, 156.98 | F | 289.24 | <.001 |
| session:exposure_z | 1, 14145.07 | F | 4.22 | .040 |
| z_age:probability:session | 2, 14152.49 | F | 2.30 | .101 |
| z_age:probability:exposure_z | 2, 158.05 | F | 4.24 | .016 |
| z_age:session:exposure_z | 1, 14148.13 | F | 3.05 | .081 |
| probability:session:exposure_z | 2, 14142.23 | F | 0.45 | .640 |
| z_age:probability:session:exposure_z | 2, 14154.51 | F | 1.70 | .182 |


## S3_risk_exposure_slope_posthoc

| Effect | Contrast | Estimate | SE | df | Stat | Value | p-value |
|---|---|---|---|---|---|---|---|
| Change in exposure slope per SD of age | probability=0.2 | -0.0001 | 0.0042 | Inf | z | -0.04 | .972 |
| Change in exposure slope per SD of age | probability=0.5 | 0.0059 | 0.0051 | Inf | z | 1.16 | .246 |
| Change in exposure slope per SD of age | probability=0.8 | 0.0151 | 0.0047 | Inf | z | 3.21 | .001 |
| Exposure slope at the mean age of the group | probability=0.2; Children (mean age 10.9) | -0.084 | 0.007 | Inf | z | -12.01 | <.001 |
| Exposure slope at the mean age of the group | probability=0.2; Adolescents (mean age 14.8) | -0.084 | 0.005 | Inf | z | -17.82 | <.001 |
| Exposure slope at the mean age of the group | probability=0.2; Adults (mean age 21.4) | -0.084 | 0.006 | Inf | z | -14.65 | <.001 |
| Exposure slope at the mean age of the group | probability=0.5; Children (mean age 10.9) | -0.018 | 0.008 | Inf | z | -2.12 | .034 |
| Exposure slope at the mean age of the group | probability=0.5; Adolescents (mean age 14.8) | -0.013 | 0.006 | Inf | z | -2.29 | .022 |
| Exposure slope at the mean age of the group | probability=0.5; Adults (mean age 21.4) | -0.005 | 0.007 | Inf | z | -0.65 | .513 |
| Exposure slope at the mean age of the group | probability=0.8; Children (mean age 10.9) | 0.027 | 0.008 | Inf | z | 3.48 | <.001 |
| Exposure slope at the mean age of the group | probability=0.8; Adolescents (mean age 14.8) | 0.040 | 0.005 | Inf | z | 7.49 | <.001 |
| Exposure slope at the mean age of the group | probability=0.8; Adults (mean age 21.4) | 0.061 | 0.006 | Inf | z | 9.51 | <.001 |


## S4_risk_probability_session_model

| Effect | df | Stat | Value | p-value |
|---|---|---|---|---|
| z_age | 1, 157.47 | F | 2.28 | .133 |
| probability | 2, 785.00 | F | 1086.38 | <.001 |
| session | 1, 785.13 | F | 0.70 | .405 |
| z_age:probability | 2, 785.00 | F | 4.18 | .016 |
| z_age:session | 1, 785.39 | F | 2.84 | .092 |
| probability:session | 2, 785.00 | F | 4.25 | .015 |
| z_age:probability:session | 2, 785.00 | F | 0.24 | .784 |


## S5_risk_probability_session_posthoc

| Effect | Contrast | df | Stat | Value | p-value |
|---|---|---|---|---|---|
| session_1 - session_2 | probability=0.2 | 785 | t | 2.696 | .007 |
| session_1 - session_2 | probability=0.5 | 785 | t | 0.134 | .894 |
| session_1 - session_2 | probability=0.8 | 785 | t | -1.385 | .166 |


## S6_pit_go_logistic

| Effect | df | Stat | Value | p-value |
|---|---|---|---|---|
| valence | 1 | Chisq | 707.12 | <.001 |
| action | 1 | Chisq | 3090.46 | <.001 |
| z_exposure | 1 | Chisq | 45.79 | <.001 |
| z_age | 1 | Chisq | 0.03 | .865 |
| session | 1 | Chisq | 53.14 | <.001 |
| valence:action | 1 | Chisq | 9.05 | .003 |
| valence:z_exposure | 1 | Chisq | 10.93 | <.001 |
| action:z_exposure | 1 | Chisq | 1534.68 | <.001 |
| valence:z_age | 1 | Chisq | 22.25 | <.001 |
| action:z_age | 1 | Chisq | 309.67 | <.001 |
| z_exposure:z_age | 1 | Chisq | 3.91 | .048 |
| valence:session | 1 | Chisq | 71.13 | <.001 |
| action:session | 1 | Chisq | 0.56 | .454 |
| z_exposure:session | 1 | Chisq | 9.07 | .003 |
| z_age:session | 1 | Chisq | 1.11 | .293 |
| valence:action:z_exposure | 1 | Chisq | 1.05 | .305 |
| valence:action:z_age | 1 | Chisq | 0.92 | .337 |
| valence:z_exposure:z_age | 1 | Chisq | 0.09 | .769 |
| action:z_exposure:z_age | 1 | Chisq | 59.12 | <.001 |
| valence:action:session | 1 | Chisq | 14.89 | <.001 |
| valence:z_exposure:session | 1 | Chisq | 0.48 | .489 |
| action:z_exposure:session | 1 | Chisq | 1.44 | .230 |
| valence:z_age:session | 1 | Chisq | 0.56 | .453 |
| action:z_age:session | 1 | Chisq | 0.18 | .669 |
| z_exposure:z_age:session | 1 | Chisq | 0.05 | .821 |
| valence:action:z_exposure:z_age | 1 | Chisq | 2.04 | .153 |
| valence:action:z_exposure:session | 1 | Chisq | 2.06 | .151 |
| valence:action:z_age:session | 1 | Chisq | 3.55 | .059 |
| valence:z_exposure:z_age:session | 1 | Chisq | 1.87 | .172 |
| action:z_exposure:z_age:session | 1 | Chisq | 1.18 | .277 |
| valence:action:z_exposure:z_age:session | 1 | Chisq | 0.94 | .333 |


## S7_pit_valence_posthoc

| Effect | Contrast | df | Stat | Value | p-value |
|---|---|---|---|---|---|
| valence contrast (lose vs win), Session 1, odds ratio | action=no-go | Inf | OR | 0.359 | <.001 |
| valence contrast (lose vs win), Session 1, odds ratio | action=go | Inf | OR | 0.244 | <.001 |


## S8_pit_exposure_slopes

| Effect | Contrast | df | Estimate | SE | z | p-value |
|---|---|---|---|---|---|---|
| exposure slope | action=no-go | Inf | -0.506 | 0.019 | -27.14 | <.001 |
| exposure slope | action=go | Inf | 0.279 | 0.020 | 13.69 | <.001 |
| exposure slope contrast | (no-go) - go | Inf | -0.784 | 0.020 | -39.17 | <.001 |


## S9_pit_pavlovian_bias

| Effect | df | Stat | Value | p-value |
|---|---|---|---|---|
| z_age | 1, 149.54 | F | 2.88 | .092 |
| session | 1, 149.01 | F | 12.13 | <.001 |
| z_age:session | 1, 149.02 | F | 0.00 | .995 |


## S10_twostep_stay

| Effect | df | Stat | Value | p-value |
|---|---|---|---|---|
| previous_reward | 1 | Chisq | 106.67 | <.001 |
| previous_transition | 1 | Chisq | 14.11 | <.001 |
| age_z | 1 | Chisq | 0.05 | .825 |
| session | 1 | Chisq | 52.14 | <.001 |
| previous_reward:previous_transition | 1 | Chisq | 81.27 | <.001 |
| previous_reward:age_z | 1 | Chisq | 8.11 | .004 |
| previous_transition:age_z | 1 | Chisq | 12.02 | <.001 |
| previous_reward:session | 1 | Chisq | 1.99 | .158 |
| previous_transition:session | 1 | Chisq | 0.75 | .387 |
| age_z:session | 1 | Chisq | 11.92 | <.001 |
| previous_reward:previous_transition:age_z | 1 | Chisq | 6.20 | .013 |
| previous_reward:previous_transition:session | 1 | Chisq | 0.97 | .325 |
| previous_reward:age_z:session | 1 | Chisq | 2.83 | .092 |
| previous_transition:age_z:session | 1 | Chisq | 0.37 | .546 |
| previous_reward:previous_transition:age_z:session | 1 | Chisq | 1.07 | .301 |

