#!/usr/bin/env python3
"""Sample description and Supplementary Table S1 from the trial-level data.

Writes to analysis/manuscript/tables/:
  sample_flow.csv              raw files -> participants -> retest pool -> analysed sample, per task, plus the N of
                               the behavioral models that use a smaller sample
  table_S1_retest_interval.csv Supplementary Table S1: days between the first run file of each session (all retest completers)
  sample_description.csv       participants by age group (ages at session 1 of the retest pool); gender, race and
                               ethnicity are in demographics_summary.csv (analysis/data_prep/export_demographics.py)

Usage:  python analysis/manuscript/sample_description.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
AR = REPO / "data" / "analysis_ready"
OUT = REPO / "analysis" / "manuscript" / "tables"


def age_group(a: pd.Series) -> pd.Series:
    return pd.Series(np.where(a < 13, "Children (10-12)", np.where(a < 18, "Adolescents (13-17)", "Adults (18-25)")), index=a.index)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    inv = pd.read_csv(AR / "raw_inventory.csv")
    sizes = pd.read_csv(AR / "sample_sizes.csv").set_index("task")
    excl = pd.read_csv(REPO / "data" / "exclusions" / "trt_excluded_participants.csv")
    rule = pd.read_csv(AR / "exclusion_rule_check.csv")

    # ---------------------------------------------------------------- sample flow
    rows = []
    for task in ("risk", "pit", "twostep"):
        s1 = inv[(inv.task == task) & (inv.session == 1)].iloc[0]
        s2 = inv[(inv.task == task) & (inv.session == 2)].iloc[0]
        r = rule[rule.task == task]
        row = dict(
            task=task,
            session1_files=int(s1.files), session1_participants=int(s1.participants),
            session2_files=int(s2.files), session2_participants=int(s2.participants),
            retest_pool=int(sizes.loc[task, "n_retest_pool"]),
            left_out_of_all_analyses=int(sizes.loc[task, "n_excluded"]),
            analysed_reliability_and_models=int(sizes.loc[task, "n_trt_participants"]),
        )
        if task == "pit":
            row["pavlovian_bias_model"] = int(len(r) - int(r["flag_gw_acc_below_.55_session1"].sum()))
        rows.append(row)
    flow = pd.DataFrame(rows)
    flow.to_csv(OUT / "sample_flow.csv", index=False)

    # ---------------------------------------------------------------- Table S1
    # Defined over every participant with a run file in both sessions (the retest completers), as in the manuscript.
    iv = pd.read_csv(AR / "retest_interval_days.csv")
    s1 = iv.groupby("task")["interval_days"].agg(N="size", mean="mean", sd="std", min="min", max="max").round(2)
    s1["N_below_14_days"] = iv.groupby("task")["interval_days"].apply(lambda x: int((x < 14).sum()))
    s1 = s1.rename(index={"risk": "Valence asymmetry task", "pit": "Pavlovian bias task", "twostep": "Model-based/model-free task"})
    s1.to_csv(OUT / "table_S1_retest_interval.csv")

    # ---------------------------------------------------------------- age groups (retest pool = participants with both sessions of the RISK task)
    age = pd.read_csv(REPO / "data" / "behavioral" / "risk" / "s1" / "data.csv", usecols=["subject", "age"]).drop_duplicates("subject")
    age = age.rename(columns={"subject": "participant"})
    age["age_group"] = age_group(age["age"])
    desc = age.groupby("age_group")["age"].agg(n="size", age_mean="mean", age_sd="std", age_min="min", age_max="max").round(2)
    desc.to_csv(OUT / "sample_description.csv")
    print(flow.T.to_string(), "\n")
    print(s1.to_string(), "\n")
    print(desc.to_string())


if __name__ == "__main__":
    main()
