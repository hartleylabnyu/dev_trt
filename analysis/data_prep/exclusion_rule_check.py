#!/usr/bin/env python3
"""Check the exclusion rules stated in the manuscript against the samples that were analysed.

The Methods describe three data-quality exclusions:
  * valence asymmetry (RISK) and model-based/model-free (two-step): "missed more than 10 trials"
  * Pavlovian bias (PIT): "overall accuracy or accuracy in the Go-to-Win condition below .50, or session data unavailable"

``data/analysis_ready/raw_run_qc.csv`` (written by raw_to_trials.py) holds the per-run quality measures, so
the rules can be evaluated for every participant of the retest pool without the raw exports. This script writes
``data/analysis_ready/exclusion_rule_check.csv`` (one row per task x participant: the measure under each rule,
whether the rule flags the participant, and whether the participant is in the analysed sample) and prints a
summary, so a mismatch between the Methods text and the analysed sample is visible at a glance.

Usage:  python analysis/data_prep/exclusion_rule_check.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]


def used_run_qc(repo: Path) -> pd.DataFrame:
    qc = pd.read_csv(repo / "data" / "analysis_ready" / "raw_run_qc.csv")
    used = pd.read_csv(repo / "data" / "analysis_ready" / "qc_participant_sessions.csv")[["task", "participant", "session", "chosen_run"]]
    q = qc.merge(used, on=["task", "participant", "session"], how="inner")
    return q[q["run_index"] == q["chosen_run"]].drop(columns="chosen_run")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=str(REPO))
    args = ap.parse_args()
    repo = Path(args.repo_root)
    q = used_run_qc(repo)
    sample = pd.read_csv(repo / "data" / "analysis_ready" / "qc_participant_sessions.csv")
    in_sample = sample[sample["session"] == 1].set_index(["task", "participant"])["in_trt_sample"]
    rows = []

    r = q[q["task"] == "risk"].pivot(index="participant", columns="session", values=["n_missed", "n_trial_rows", "n_rt_lt150"])
    r.columns = [f"{a}_s{b}" for a, b in r.columns]
    r["flag_missed_gt10_either_session"] = (r["n_missed_s1"] > 10) | (r["n_missed_s2"] > 10)
    r["flag_incomplete_run"] = (r["n_trial_rows_s1"] < 240 + r["n_missed_s1"]) | (r["n_trial_rows_s2"] < 240 + r["n_missed_s2"])
    r["flag_short_rt_gt10_either_session"] = (r["n_rt_lt150_s1"] > 10) | (r["n_rt_lt150_s2"] > 10)
    r.insert(0, "task", "risk")
    rows.append(r.reset_index())

    p = q[q["task"] == "pit"].pivot(index="participant", columns="session", values=["acc_all", "acc_gw", "n_trial_rows"])
    p.columns = [f"{a}_s{b}" for a, b in p.columns]
    p["flag_acc_below_.50_either_session"] = (
        (p[["acc_all_s1", "acc_gw_s1", "acc_all_s2", "acc_gw_s2"]] < 0.5).any(axis=1)
    )
    p["flag_gw_acc_below_.55_session1"] = p["acc_gw_s1"] < 0.55 - 1e-8
    p.insert(0, "task", "pit")
    rows.append(p.reset_index())

    t = q[q["task"] == "twostep"].pivot(index="participant", columns="session", values=["n_missed_rt_2", "n_invalid_trials", "n_missed_rt_1"])
    t.columns = [f"{a}_s{b}" for a, b in t.columns]
    t["flag_missed_rt2_gt10_session1"] = t["n_missed_rt_2_s1"] > 10
    t["flag_missed_rt2_gt10_either_session"] = (t["n_missed_rt_2_s1"] > 10) | (t["n_missed_rt_2_s2"] > 10)
    t["flag_invalid_trials_gt10_either_session"] = (t["n_invalid_trials_s1"] > 10) | (t["n_invalid_trials_s2"] > 10)
    reject = pd.read_csv(repo / "data" / "exclusions" / "reject_rt_TS.csv")
    t["in_legacy_reject_list"] = t.index.isin(reject["participant_ID"])
    t["flagged_in_legacy_reject_list"] = t.index.isin(reject.loc[reject["missed_rt_2_gt_10"] > 0, "participant_ID"])
    t.insert(0, "task", "twostep")
    rows.append(t.reset_index())

    out = pd.concat(rows, ignore_index=True)
    out["in_analysed_sample"] = [bool(in_sample.get((a, b), False)) for a, b in zip(out["task"], out["participant"])]
    path = repo / "data" / "analysis_ready" / "exclusion_rule_check.csv"
    out.to_csv(path, index=False)

    print("Participants in the retest pool vs. in the analysed sample:")
    print(out.groupby("task")["in_analysed_sample"].agg(pool="size", analysed="sum").to_string())
    for task, rules in {
        "risk": ["flag_missed_gt10_either_session", "flag_incomplete_run", "flag_short_rt_gt10_either_session"],
        "pit": ["flag_acc_below_.50_either_session", "flag_gw_acc_below_.55_session1"],
        "twostep": ["flag_missed_rt2_gt10_session1", "flag_missed_rt2_gt10_either_session", "flag_invalid_trials_gt10_either_session",
                    "flagged_in_legacy_reject_list"],
    }.items():
        d = out[out["task"] == task]
        print(f"\n{task}: rule -> flagged | flagged and analysed | flagged and left out")
        for rule in rules:
            f = d[rule].astype("boolean").fillna(False).astype(bool)
            print(f"  {rule:42s} {int(f.sum()):3d} | {int((f & d['in_analysed_sample']).sum()):3d} | {int((f & ~d['in_analysed_sample']).sum()):3d}"
                  f"   flagged ids: {sorted(d.loc[f, 'participant'].tolist())[:25]}")
        left_out = sorted(d.loc[~d["in_analysed_sample"], "participant"].tolist())
        print(f"  left out of the analysed sample: {left_out}")
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
