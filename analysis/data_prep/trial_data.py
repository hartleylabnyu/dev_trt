#!/usr/bin/env python3
"""Cleaned trial-level data for the three test-retest (TRT) tasks.

This module is the single source of truth for trial-level data: every fitting, recovery,
reliability and behavioral-model script loads data through it, so a cleaning rule is applied
(and documented) in exactly one place.

Input files (regenerated from the raw exports by ``raw_to_trials.py``; shipped in the repository):
    data/behavioral/risk/s{1,2}/data.csv
    data/behavioral/pit/s{1,2}/pgng.csv
    data/behavioral/twostep/s{1,2}/twostep_trials.csv
    data/exclusions/trt_excluded_participants.csv        participants left out of the analyses

Cleaning rules
--------------
Runs      A participant can have more than one run of a task in a session (a repeated attempt).
          One run is used: the earliest run that holds every trial of the task (240 RISK, 240 PIT,
          200 two-step trials); if no run is complete, the run with the most trials. The other runs
          are listed in the QC table and never enter an analysis.
RISK      Real trials (block > 0) with a recorded choice.
PIT       The two experimental blocks (blocks 2-3). A missing response is a No-Go.
TWOSTEP   200 trials per run. A trial is used only if both choices are 1/2, the transition is
          'common'/'rare' and the reward is 0/1; this mask is applied BEFORE any recoding
          (recoding first silently turns a missing response into a valid-looking choice).
          ``twostep_rule='legacy'`` additionally reproduces the preprocessing of the original
          session-2 file (first 9 trials removed and every trial with a missing value in any exported
          column dropped); see docs/reproduction.md.

Participants are 'TRT participants' if they have usable data in both sessions and are not listed in
``data/exclusions/trt_excluded_participants.csv``.

Run ``python analysis/data_prep/trial_data.py`` to (re)write the QC tables and the cleaned trial
files used by the R scripts in ``data/analysis_ready/``.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
EXPECTED_TRIALS = {"risk": 240, "pit": 240, "twostep": 200}
ID_COL = {"risk": "subject", "pit": "subject", "twostep": "participant_id"}
RAW_ID_COL = {"risk": "subject", "pit": "subject", "twostep": "participant_ID"}
FILE_NAME = {"risk": "data.csv", "pit": "pgng.csv", "twostep": "twostep_trials.csv"}
FIRST_TRIALS_DROPPED_LEGACY_S2 = 9
# Columns whose missing values made the original session-2 export drop a trial (``drop_na()`` over every
# column that was kept), in the names used by data/behavioral/twostep/s*/twostep_trials.csv.
LEGACY_S2_DROPNA = ["gender", "transition", "reward", "choice_1", "choice_2", "rt_1", "rt_2", "age", "time_elapsed",
                    "rocket_color_right", "rocket_color_left", "alien_selected", "planet_image", "state_1_key", "state_2_key"]


def _beh(repo: Path, task: str, session: int) -> Path:
    return Path(repo) / "data" / "behavioral" / task / f"s{session}" / FILE_NAME[task]


def excluded_participants(task: str, repo: Path = REPO) -> pd.DataFrame:
    p = Path(repo) / "data" / "exclusions" / "trt_excluded_participants.csv"
    if not p.exists():
        return pd.DataFrame(columns=["task", "participant", "reason"])
    d = pd.read_csv(p)
    return d[d["task"] == task].reset_index(drop=True)


def choose_runs(d: pd.DataFrame, id_col: str, valid_col: str, expected: int) -> pd.DataFrame:
    """One row per participant x session: the run that is used and how many runs there were.

    The used run is the earliest one with at least ``expected`` valid trials; if none is that
    complete, the run with the most valid trials (earliest on ties)."""
    cnt = d.groupby([id_col, "session", "run_index"])[valid_col].sum().rename("n_valid").reset_index()
    cnt["complete"] = cnt["n_valid"] >= expected
    cnt = cnt.sort_values([id_col, "session", "complete", "n_valid", "run_index"], ascending=[True, True, False, False, True])
    chosen = cnt.groupby([id_col, "session"], sort=False).head(1).rename(columns={"run_index": "chosen_run", "n_valid": "n_trials_clean"})
    n_runs = cnt.groupby([id_col, "session"]).size().rename("n_runs").reset_index()
    n_all = cnt.groupby([id_col, "session"])["n_valid"].sum().rename("n_trials_all_runs").reset_index()
    return chosen.drop(columns="complete").merge(n_runs, on=[id_col, "session"]).merge(n_all, on=[id_col, "session"])


# ------------------------------------------------------------------ RISK
def _read_sessions(repo: Path, task: str) -> pd.DataFrame:
    frames = []
    for ses in (1, 2):
        d = pd.read_csv(_beh(repo, task, ses), low_memory=False)
        d["session"] = ses
        d["_order"] = np.arange(len(d))
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def _used_run_rows(d: pd.DataFrame, id_col: str, expected: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Rows of the used run of every participant x session (and the QC table)."""
    d = d.copy()
    d["_valid"] = d["choice"].notna()
    qc = choose_runs(d, id_col, "_valid", expected)
    d = d.merge(qc[[id_col, "session", "chosen_run"]], on=[id_col, "session"], how="left")
    return d[(d["run_index"] == d["chosen_run"]) & d["_valid"]].drop(columns=["_valid", "chosen_run"]), qc


def load_risk(repo: Path = REPO, twostep_rule: str = "all") -> Tuple[pd.DataFrame, pd.DataFrame]:
    data, qc = _used_run_rows(_read_sessions(repo, "risk"), "subject", EXPECTED_TRIALS["risk"])
    data["R"] = (data["points"].astype(float) > 0).astype(int)
    data["Y"] = data["choice"].astype(int)
    data["K"] = data["bandit"].astype(int)
    return data.sort_values(["subject", "session", "block", "trial"]).reset_index(drop=True), qc


# ------------------------------------------------------------------ PIT
def load_pit(repo: Path = REPO, twostep_rule: str = "all") -> Tuple[pd.DataFrame, pd.DataFrame]:
    data, qc = _used_run_rows(_read_sessions(repo, "pit"), "subject", EXPECTED_TRIALS["pit"])
    data["Y"] = data["choice"].astype(int)
    data["K"] = data["stimulus"].astype(int)
    data["V"] = data["valence"].map({"win": 1, "lose": 0}).astype(int)
    data["R"] = np.where(data["V"] == 1, data["outcome"] > 5, data["outcome"] > -5).astype(int)
    return data.sort_values(["subject", "session", "block", "trial"]).reset_index(drop=True), qc


# ------------------------------------------------------------------ TWO-STEP
def load_twostep(repo: Path = REPO, twostep_rule: str = "all") -> Tuple[pd.DataFrame, pd.DataFrame]:
    if twostep_rule not in ("all", "legacy"):
        raise ValueError("twostep_rule must be 'all' or 'legacy'")
    df = _read_sessions(repo, "twostep").rename(columns={"participant_ID": "participant_id"})
    df["_row"] = np.arange(len(df))
    c1 = pd.to_numeric(df["choice_1"], errors="coerce")
    c2 = pd.to_numeric(df["choice_2"], errors="coerce")
    rw = pd.to_numeric(df["reward"], errors="coerce")
    tr = df["transition"].astype("string").str.strip().str.lower()
    df["_valid"] = (c1.isin([1, 2]) & c2.isin([1, 2]) & tr.isin(["common", "rare"]) & rw.isin([0, 1])).to_numpy()
    if twostep_rule == "legacy":
        legacy_drop = (df["session"] == 2) & ((df["trial"] <= FIRST_TRIALS_DROPPED_LEGACY_S2) | df[LEGACY_S2_DROPNA].isna().any(axis=1))
        df["_valid"] &= ~legacy_drop
    # raw_to_trials.py only keeps complete runs (>= 740 export rows), so any run qualifies as complete
    qc = choose_runs(df, "participant_id", "_valid", expected=1)
    df = df.merge(qc[["participant_id", "session", "chosen_run"]], on=["participant_id", "session"], how="left")
    keep = (df["run_index"] == df["chosen_run"]) & df["_valid"]
    out = df.loc[keep, ["_row", "participant_id", "session", "trial"]].copy()
    c1, c2 = pd.to_numeric(df.loc[keep, "choice_1"]), pd.to_numeric(df.loc[keep, "choice_2"])
    out["c1"] = (c1 == 2).astype(int)
    out["c2"] = (c2 == 2).astype(int)
    out["transition_bin"] = df.loc[keep, "transition"].astype(str).str.strip().str.lower().eq("common").astype(int)
    out["r"] = pd.to_numeric(df.loc[keep, "reward"]).astype(int)
    out["st"] = np.where(
        ((out["c1"] == 0) & (out["transition_bin"] == 1)) | ((out["c1"] == 1) & (out["transition_bin"] == 0)), 1, 2
    )
    out["age"] = pd.to_numeric(df.loc[keep, "age"], errors="coerce")
    out = out.sort_values(["participant_id", "session", "_row"], kind="stable").reset_index(drop=True)
    return out, qc


LOADERS = {"risk": load_risk, "pit": load_pit, "twostep": load_twostep}


def load_task(task: str, repo: Path = REPO, twostep_rule: str = "all") -> Tuple[pd.DataFrame, pd.DataFrame]:
    return LOADERS[task](repo, twostep_rule=twostep_rule)


def trt_participants(task: str, data: pd.DataFrame, repo: Path = REPO) -> list:
    """Participants with usable data in both sessions who are not on the exclusion list."""
    idc = ID_COL[task]
    n = data.groupby(idc)["session"].nunique()
    ids = set(n[n == 2].index.tolist())
    ids -= set(excluded_participants(task, repo)["participant"].astype(int))
    return sorted(ids)


def session1_age(task: str, repo: Path = REPO) -> pd.Series:
    """Age (years) recorded in the task's session-1 run that is used, indexed by participant id."""
    d, qc = load_task(task, repo)
    idc = ID_COL[task]
    raw = pd.read_csv(_beh(repo, task, 1), usecols=[RAW_ID_COL[task], "run_index", "age"])
    raw = raw.rename(columns={RAW_ID_COL[task]: idc})
    ch = qc[qc["session"] == 1][[idc, "chosen_run"]]
    raw = raw.merge(ch, on=idc)
    raw = raw[raw["run_index"] == raw["chosen_run"]].dropna(subset=["age"])
    return raw.groupby(idc)["age"].first().rename("age")


def build_qc(repo: Path = REPO) -> Tuple[pd.DataFrame, pd.DataFrame]:
    rows, parts = [], []
    for task in ("risk", "pit", "twostep"):
        data, qc = load_task(task, repo)
        ids = trt_participants(task, data, repo)
        idc = ID_COL[task]
        pool = data.groupby(idc)["session"].nunique()
        qc = qc.rename(columns={idc: "participant"})
        qc.insert(0, "task", task)
        qc["in_trt_sample"] = qc["participant"].isin(ids)
        parts.append(qc)
        sub = data[data[idc].isin(ids)]
        rows.append(
            dict(
                task=task,
                n_retest_pool=int((pool == 2).sum()),
                n_excluded=int((pool == 2).sum() - len(ids)),
                n_trt_participants=len(ids),
                n_trials_clean=len(sub),
                n_trials_design=len(ids) * 2 * EXPECTED_TRIALS[task],
                n_participants_with_repeated_run=int(qc[(qc["in_trt_sample"]) & (qc["n_runs"] > 1)]["participant"].nunique()),
            )
        )
    return pd.DataFrame(rows), pd.concat(parts, ignore_index=True)


def write_clean(repo: Path = REPO) -> None:
    """Write the cleaned trial files (original columns; the used run of each analysed participant only)
    for the R scripts: data/analysis_ready/behavioral/<task>/s<N>/<file name>."""
    for task in ("risk", "pit", "twostep"):
        data, qc = load_task(task, repo)
        ids = set(trt_participants(task, data, repo))
        idc, rawid = ID_COL[task], RAW_ID_COL[task]
        for ses in (1, 2):
            src = pd.read_csv(_beh(repo, task, ses), low_memory=False, dtype=str, keep_default_na=False)
            ch = qc[(qc["session"] == ses)][[idc, "chosen_run"]].rename(columns={idc: rawid})
            ch[rawid] = ch[rawid].astype(int).astype(str)
            src = src.merge(ch, on=rawid, how="inner")
            src = src[src[rawid].astype(int).isin(ids) & (src["run_index"].astype(int) == src["chosen_run"].astype(int))]
            dest = repo / "data" / "analysis_ready" / "behavioral" / task / f"s{ses}" / FILE_NAME[task]
            dest.parent.mkdir(parents=True, exist_ok=True)
            src.drop(columns=["chosen_run"]).to_csv(dest, index=False)
    print(f"Wrote cleaned trial files to {repo / 'data' / 'analysis_ready' / 'behavioral'}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=str(REPO))
    args = ap.parse_args()
    repo = Path(args.repo_root)
    write_clean(repo)
    summary, qc = build_qc(repo)
    out = repo / "data" / "analysis_ready"
    out.mkdir(parents=True, exist_ok=True)
    summary.to_csv(out / "sample_sizes.csv", index=False)
    qc.to_csv(out / "qc_participant_sessions.csv", index=False)
    for task in ("risk", "pit", "twostep"):
        data, _ = load_task(task, repo)
        ids = trt_participants(task, data, repo)
        age = session1_age(task, repo).reindex(ids)
        age.index.name = "participant"
        if age.isna().any():
            raise ValueError(f"{task}: missing session-1 age for {age[age.isna()].index.tolist()}")
        age.reset_index().to_csv(out / f"age_session1_{task}.csv", index=False)
    print(summary.to_string(index=False))
    rep = qc[(qc["in_trt_sample"]) & (qc["n_runs"] > 1)]
    if len(rep):
        print("\nAnalysed participants with more than one run in a session (the earliest complete run is used):")
        print(rep[["task", "participant", "session", "n_runs", "chosen_run", "n_trials_clean", "n_trials_all_runs"]].to_string(index=False))


if __name__ == "__main__":
    main()
