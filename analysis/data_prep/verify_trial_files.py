#!/usr/bin/env python3
"""Compare trial-level files regenerated from the raw exports with the files in data/behavioral.

For each task and session the regenerated rows (``raw_to_trials.py``) and the shipped rows are
compared as multisets on the columns the analyses use. The report lists, per task/session:

  rows only in the regenerated file   (shipped file is missing data present in the raw export)
  rows only in the shipped file       (shipped file contains rows that are not in the raw export)
  participants only in one of them

so that every difference between the shipped files and the raw exports is accounted for.

Usage:
    python analysis/data_prep/verify_trial_files.py --regenerated /tmp/regenerated [--task risk]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]

TWOSTEP_COLS = ["participant_ID", "trial", "transition", "reward", "choice_1", "choice_2", "rt_1", "rt_2", "time_elapsed"]
# Columns whose missing values made the original session-2 export drop a trial (see raw_to_trials.py)
TWOSTEP_DROPNA = ["transition", "reward", "choice_1", "choice_2", "rt_1", "rt_2", "age", "time_elapsed", "rocket_color_right",
                  "rocket_color_left", "alien_selected", "planet_image", "state_1_key", "state_2_key", "gender"]

SPEC = {
    "pit": dict(file="pgng.csv", id="subject",
                cols=["subject", "session", "block", "trial", "exposure", "valence", "action", "robot", "rune", "rune_set", "correct",
                      "choice", "rt", "accuracy", "sham", "outcome", "total_keys"]),
    "risk": dict(file="data.csv", id="subject",
                 cols=["subject", "age", "block", "trial", "exposure", "bandit", "probability", "stimulus", "color", "points",
                       "key_press", "choice", "rt", "outcome", "minimum_resolution", "browser_interactions"]),
}


def normalise(df: pd.DataFrame, cols: list) -> pd.DataFrame:
    d = df[cols].copy()
    for c in d.columns:
        if d[c].dtype == object:
            d[c] = d[c].astype(str)
        else:
            d[c] = d[c].astype(float).round(4)
    return d


def compare(task: str, regen_dir: Path, ship_dir: Path) -> pd.DataFrame:
    spec = SPEC[task]
    rows = []
    for ses in (1, 2):
        new = pd.read_csv(regen_dir / task / f"s{ses}" / spec["file"], low_memory=False)
        old = pd.read_csv(ship_dir / task / f"s{ses}" / spec["file"], low_memory=False)
        keep_new = new[new[spec["id"]].isin(set(old[spec["id"]]))]
        a, b = normalise(keep_new, spec["cols"]), normalise(old, spec["cols"])
        a["_n"] = a.groupby(spec["cols"], dropna=False).cumcount()
        b["_n"] = b.groupby(spec["cols"], dropna=False).cumcount()
        m = a.merge(b, on=spec["cols"] + ["_n"], how="outer", indicator=True)
        only_new = m[m["_merge"] == "left_only"]
        only_old = m[m["_merge"] == "right_only"]
        rows.append(
            dict(task=task, session=ses,
                 participants_regenerated=new[spec["id"]].nunique(), participants_shipped=old[spec["id"]].nunique(),
                 participants_only_regenerated=len(set(new[spec["id"]]) - set(old[spec["id"]])),
                 participants_only_shipped=len(set(old[spec["id"]]) - set(new[spec["id"]])),
                 rows_regenerated_for_shipped_participants=len(keep_new), rows_shipped=len(old),
                 rows_identical=int((m["_merge"] == "both").sum()),
                 rows_only_regenerated=len(only_new), rows_only_shipped=len(only_old),
                 participants_with_rows_only_shipped=int(only_old[spec["id"]].nunique()))
        )
    return pd.DataFrame(rows)


def compare_twostep(regen_dir: Path, ship_dir: Path) -> pd.DataFrame:
    """The shipped session-1 file keeps all 200 trials of every participant (missing values stay NaN); the shipped
    session-2 file dropped trials with any missing value and the first 9 trials (``trial > 9``). The regenerated
    all-trials file is put through the same two rules before it is compared, so the comparison tests that the
    raw exports reproduce the shipped rows."""
    rows = []
    for ses in (1, 2):
        new = pd.read_csv(regen_dir / "twostep" / f"s{ses}" / "twostep_trials.csv", low_memory=False)
        old = pd.read_csv(ship_dir / "twostep" / f"s{ses}" / "MBMF_data_processed_2.csv", low_memory=False)
        keep = new[new["participant_ID"].isin(set(old["participant_ID"]))].copy()
        if ses == 2:
            keep = keep.dropna(subset=TWOSTEP_DROPNA)
            keep = keep[keep["trial"] > 9]
        a, b = normalise(keep, TWOSTEP_COLS), normalise(old, TWOSTEP_COLS)
        m = a.merge(b, on=TWOSTEP_COLS, how="outer", indicator=True)
        rows.append(dict(task="twostep", session=ses,
                         participants_regenerated=new["participant_ID"].nunique(), participants_shipped=old["participant_ID"].nunique(),
                         participants_only_regenerated=len(set(new["participant_ID"]) - set(old["participant_ID"])),
                         participants_only_shipped=len(set(old["participant_ID"]) - set(new["participant_ID"])),
                         rows_regenerated_for_shipped_participants=len(keep), rows_shipped=len(old),
                         rows_identical=int((m["_merge"] == "both").sum()),
                         rows_only_regenerated=int((m["_merge"] == "left_only").sum()),
                         rows_only_shipped=int((m["_merge"] == "right_only").sum()),
                         participants_with_rows_only_shipped=int(m[m["_merge"] == "right_only"]["participant_ID"].nunique())))
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--regenerated", required=True)
    ap.add_argument("--shipped", default=str(REPO / "data" / "behavioral"))
    ap.add_argument("--task", choices=list(SPEC) + ["twostep"], default="risk")
    args = ap.parse_args()
    if args.task == "twostep":
        rep = compare_twostep(Path(args.regenerated), Path(args.shipped))
    else:
        rep = compare(args.task, Path(args.regenerated), Path(args.shipped))
    print(rep.T.to_string())


if __name__ == "__main__":
    main()
