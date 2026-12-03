#!/usr/bin/env python3
"""Raw Pavlovia exports -> trial-level behavioral files for the three TRT tasks.

The raw exports contain participant identifiers and browser metadata and are NOT part of
this repository (``data/raw/`` is git-ignored). This script is the documented bridge from
a local copy of the raw exports to the de-identified trial-level files that every other
script in the repository starts from (``data/behavioral/``). Re-running it on the
raw exports regenerates those files; ``verify_trial_files.py`` compares the result with the
files shipped in the repository.

Expected raw layout (what ``setup_raw_data.sh`` creates; one folder of per-run CSVs each)::

    <raw-root>/risk/s1   <raw-root>/risk/s2
    <raw-root>/pit/s1    <raw-root>/pit/s2
    <raw-root>/twostep/s1  <raw-root>/twostep/s2

``s1`` = initial session, ``s2`` = retest session. Every CSV is one run of one task by one
participant; the run's date/time is part of its file name.

Rules (all of them are applied identically in both sessions)
-----------------------------------------------------------
RISK     real trials only (``block > 0``); trials without a choice are dropped, as are
         rows of the test participant 999. One row per trial per run.
PIT      the two experimental blocks (``block > 1``; block 1 is practice); a missing
         response is a valid No-Go (choice 0) and a space bar press a Go (choice 1).
TWOSTEP  real trials only; each trial is a stage-1 row plus a stage-2 row; all 200 trials
         per run are kept and a missed response stays missing (NaN) so that the analysis
         scripts, not this script, decide what to do with it.

Participants are kept if they have at least one run in BOTH sessions (the retest pool).
Every run carries ``run`` (its timestamp) and ``run_index`` (1 = earliest run of that
participant in that session) so repeated attempts are explicit; choosing among repeated
attempts is done in ``trial_data.py``.

Usage::

    python analysis/data_prep/raw_to_trials.py --raw-root /path/to/raw --out /tmp/regenerated
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

RUN_RE = re.compile(r"(\d{4}-\d{2}-\d{2})_(\d{2})h(\d{2})\.(\d{2})\.(\d+)")
TASKS = ("risk", "pit", "twostep")


def run_stamp(filename: str) -> str:
    """Sortable timestamp of a run, taken from its file name (YYYY-MM-DD_HH:MM:SS.mmm)."""
    m = RUN_RE.search(filename)
    if not m:
        return "0000-00-00_00:00:00.000"
    d, hh, mm, ss, ms = m.groups()
    return f"{d}_{hh}:{mm}:{ss}.{int(ms):03d}"


def read_runs(folder: Path, usecols: Optional[List[str]] = None, id_col: str = "participantId",
              only_files: Optional[set] = None, stats: Optional[dict] = None):
    """Yield (filename, DataFrame) for each readable run in ``folder`` in sorted file order.

    ``stats`` (optional) is filled with the number of files found, empty, unreadable and without a
    participant id, so the participant flow can be reported."""
    stats = stats if stats is not None else {}
    for k in ("files", "empty", "unreadable", "no_participant"):
        stats.setdefault(k, 0)
    for path in sorted(p for p in folder.iterdir() if p.suffix.lower() == ".csv"):
        if only_files is not None and path.name not in only_files:
            continue
        stats["files"] += 1
        if path.stat().st_size == 0:
            stats["empty"] += 1
            continue
        try:
            x = pd.read_csv(path, low_memory=False)
        except Exception:
            # Truncated exports (unterminated quote); see docs/raw_data_notes.md. The original export
            # scripts skipped them as well.
            stats["unreadable"] += 1
            continue
        if id_col not in x.columns or not (x[id_col].notna() & (x[id_col] != 999)).any():
            stats["no_participant"] += 1
            continue
        pid = x[id_col][x[id_col].notna() & (x[id_col] != 999)].iloc[0]
        stats.setdefault("file_runs", []).append((int(pid), run_stamp(path.name)))
        if usecols is not None:
            x = x.reindex(columns=usecols)  # runs that stopped early lack some columns
        yield path.name, x


def add_run_index(df: pd.DataFrame, id_col: str) -> pd.DataFrame:
    """run_index = rank of the run's timestamp among that participant's runs in the session."""
    order = (
        df[[id_col, "run"]].drop_duplicates().sort_values([id_col, "run"]).assign(run_index=lambda d: d.groupby(id_col).cumcount() + 1)
    )
    return df.merge(order, on=[id_col, "run"], how="left")


# ----------------------------------------------------------------------------- RISK
RISK_COLS = ["participantId", "subject", "age", "block", "trial", "exposure", "bandit", "probability", "stimulus", "color",
             "points", "key_press", "choice", "rt", "outcome", "minimum_resolution", "browser_interactions", "phase"]


def risk_session(folder: Path, session: int, stats: Optional[dict] = None) -> pd.DataFrame:
    frames = []
    stats = stats if stats is not None else {}
    qc = stats.setdefault("qc_rows", [])
    for name, x in read_runs(folder, RISK_COLS, stats=stats):
        x = x[x["subject"] != 999].copy()
        x["choice"] = pd.to_numeric(x["choice"], errors="coerce")
        real = x[(x["block"] > 0) & (x["phase"] == "experiment")]
        rt = pd.to_numeric(real["rt"], errors="coerce")
        if len(real):
            qc.append(dict(task="risk", session=session, participant=int(real["participantId"].iloc[0]), run=run_stamp(name),
                           n_trial_rows=len(real), n_missed=int(real["choice"].isna().sum()), n_rt_lt150=int((rt < 150).sum())))
        x = x[x["choice"].notna() & (x["block"] > 0)]
        if x.empty:
            continue
        x["run"] = run_stamp(name)
        frames.append(x)
    d = pd.concat(frames, ignore_index=True)
    d["subject"] = d["participantId"].astype(int)
    d["stimulus"] = d["stimulus"].astype(str).str.replace(r".*/(.*?)\.svg", r"\1", regex=True)
    d["session"] = session
    d = add_run_index(d, "subject")
    cols = ["subject", "age", "block", "trial", "exposure", "bandit", "probability", "stimulus", "color", "points", "key_press",
            "choice", "rt", "outcome", "minimum_resolution", "browser_interactions", "session", "run", "run_index"]
    return d[cols]



# ----------------------------------------------------------------------------- PIT
PIT_COLS = ["participantId", "subject", "age", "block", "trial", "valence", "action", "rune", "rune_set", "correct", "choice", "rt",
            "accuracy", "sham", "outcome", "total_keys", "sub"]


def pit_session(folder: Path, session: int, only_files: Optional[set] = None, stats: Optional[dict] = None) -> pd.DataFrame:
    frames = []
    for name, x in read_runs(folder, PIT_COLS, only_files=only_files, stats=stats):
        x = x[x["sub"].notna() & (x["subject"] != 999) & (x["block"] > 1)].copy()
        if x.empty:
            continue
        x["run"] = run_stamp(name)
        x["_file_order"] = len(frames)
        frames.append(x)
    d = pd.concat(frames, ignore_index=True)
    stats = stats if stats is not None else {}
    for c in ("block", "trial", "accuracy", "sham", "total_keys", "age"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    # Go = space bar (blank in the export), No-Go / no response = -1.
    d["choice"] = np.where(d["choice"].astype(str).str.strip().isin(["-1", "-1.0"]), 0, 1)
    d["correct"] = np.where(d["correct"].astype(str).str.strip().isin(["-1", "-1.0"]), 0, 1)
    rt = pd.to_numeric(d["rt"], errors="coerce")
    d["rt"] = rt.where(rt != -1)
    d["outcome"] = pd.to_numeric(d["outcome"].astype(str).str.replace("+", "", regex=False), errors="coerce")
    d["robot"] = np.select(
        [(d.action == "go") & (d.valence == "win"), (d.action == "go") & (d.valence == "lose"),
         (d.action == "no-go") & (d.valence == "win"), (d.action == "no-go") & (d.valence == "lose")],
        ["gw", "gal", "ngw", "ngal"], default=None)
    # stimulus id: 10 x the order in which each rune is first met across all runs of the session
    order = {r: (i + 1) * 10 for i, r in enumerate(pd.unique(d["rune"]))}
    d["stimulus"] = d["rune"].map(order)
    # exposure: running count of each rune within a run, in presentation order
    d["exposure"] = d.groupby(["run", "participantId", "subject", "rune"], sort=False).cumcount() + 1
    d["subject"] = d["participantId"].astype(int)
    d["session"] = session
    d["runsheet"] = "NA"
    qc = stats.setdefault("qc_rows", [])
    for (pid, run), g in d.groupby(["subject", "run"]):
        gw = g[g["robot"] == "gw"]
        qc.append(dict(task="pit", session=session, participant=int(pid), run=run, n_trial_rows=len(g),
                       acc_all=float(g["accuracy"].mean()), acc_gw=float(gw["accuracy"].mean()) if len(gw) else np.nan,
                       n_no_response=int(g["rt"].isna().sum()), n_rt_lt150=int((g["rt"] < 150).sum())))
    d = add_run_index(d, "subject")
    cols = ["subject", "session", "block", "runsheet", "trial", "exposure", "stimulus", "valence", "action", "robot", "rune", "rune_set",
            "correct", "choice", "rt", "accuracy", "sham", "outcome", "total_keys", "age", "run", "run_index"]
    return d[cols]

# ----------------------------------------------------------------------------- TWO-STEP
TWOSTEP_COLS = ["trial_index", "participant_ID", "subject_id", "gender", "choice", "rt", "age", "trial_stage", "transition",
                "practice_trial", "reward", "time_elapsed", "right_text", "left_text", "chosen_text", "planet_text", "key_press"]


def twostep_session(folder: Path, session: int, min_rows: int = 740, stats: Optional[dict] = None) -> pd.DataFrame:
    """One row per trial (1..200) per complete run. Runs with fewer than ``min_rows`` rows are
    incomplete sessions and are not used."""
    frames = []
    stats = stats if stats is not None else {}
    stats.setdefault("incomplete_runs", 0)
    for name, x in read_runs(folder, TWOSTEP_COLS, id_col="participant_ID", stats=stats):
        if len(x) < min_rows:
            stats["incomplete_runs"] += 1
            continue
        r = x[x["practice_trial"] == "real"].copy()
        r["stage"] = r["trial_stage"].astype(str)
        r = r[r["stage"].isin(["1", "2"])].sort_values("trial_index", kind="stable")
        r["trial"] = np.ceil(np.arange(1, len(r) + 1) / 2).astype(int)
        s1 = r[r["stage"] == "1"].set_index("trial")
        s2 = r[r["stage"] == "2"].set_index("trial")
        t = pd.DataFrame(
            {
                "participant_ID": int(r["participant_ID"].dropna().iloc[0]),
                "gender": r["gender"].dropna().iloc[0] if r["gender"].notna().any() else np.nan,
                "age": pd.to_numeric(r["age"], errors="coerce").dropna().iloc[0] if pd.to_numeric(r["age"], errors="coerce").notna().any() else np.nan,
                "choice_1": s1["choice"],
                "rt_1": pd.to_numeric(s1["rt"], errors="coerce"),
                "rocket_color_left": s1["left_text"],
                "rocket_color_right": s1["right_text"],
                "state_1_key": s1["key_press"],
                "time_elapsed_1": s1["time_elapsed"],
                "transition": s2["transition"],
                "reward": s2["reward"],
                "choice_2": s2["choice"],
                "rt_2": pd.to_numeric(s2["rt"], errors="coerce"),
                "alien_selected": s2["chosen_text"],
                "planet_image": s2["planet_text"],
                "state_2_key": s2["key_press"],
                "time_elapsed": s2["time_elapsed"],
            }
        ).reset_index()
        t["run"] = run_stamp(name)  # used to order runs / compute the retest interval; not written out
        c1, c2 = pd.to_numeric(t["choice_1"], errors="coerce"), pd.to_numeric(t["choice_2"], errors="coerce")
        valid = c1.isin([1, 2]) & c2.isin([1, 2]) & t["transition"].isin(["common", "rare"]) & pd.to_numeric(t["reward"], errors="coerce").isin([0, 1])
        stats.setdefault("qc_rows", []).append(dict(
            task="twostep", session=session, participant=int(t["participant_ID"].iloc[0]), run=t["run"].iloc[0], n_trial_rows=len(t),
            n_invalid_trials=int((~valid).sum()), n_missed_rt_1=int((t["rt_1"].isna() | (t["rt_1"] == 0)).sum()),
            n_missed_rt_2=int((t["rt_2"].isna() | (t["rt_2"] == 0)).sum()),
            n_rt_lt150_1=int((t["rt_1"] < 150).sum()), n_rt_lt150_2=int((t["rt_2"] < 150).sum())))
        frames.append(t)
    d = pd.concat(frames, ignore_index=True)
    d["session"] = session
    d = add_run_index(d, "participant_ID")
    return d


def retest_pool(s1: pd.DataFrame, s2: pd.DataFrame, id_col: str) -> List[int]:
    return sorted(set(s1[id_col].astype(int)) & set(s2[id_col].astype(int)))


def interval_days(file_runs_1: list, file_runs_2: list) -> pd.Series:
    """Days between the first run file of the initial session and the first run file of the retest session, for every
    participant with a run file in both sessions (also runs that never reached the task trials)."""
    def first(fr):
        d = pd.DataFrame(fr, columns=["participant", "run"])
        return pd.to_datetime(d.groupby("participant")["run"].min().str[:10])
    a, b = first(file_runs_1), first(file_runs_2)
    both = a.index.intersection(b.index)
    return (b[both] - a[both]).dt.days.rename("interval_days")


def tidy(d: pd.DataFrame) -> pd.DataFrame:
    """Write whole-number float columns (counts, indices) as integers; leave measurements such as rt as they are."""
    d = d.copy()
    for c in d.columns:
        if d[c].dtype.kind == "f" and c not in ("rt", "rt_1", "rt_2"):
            v = d[c].dropna()
            if len(v) and (v % 1 == 0).all():
                d[c] = d[c].astype("Int64")
    return d


def inventory_row(task: str, session: int, d: pd.DataFrame, id_col: str, expected: int, stats: dict) -> dict:
    runs = d.groupby([id_col, "run"]).size()
    complete = runs[runs >= expected]
    return dict(task=task, session=session, files=stats.get("files", 0), empty=stats.get("empty", 0),
                unreadable=stats.get("unreadable", 0), no_participant=stats.get("no_participant", 0),
                incomplete_runs_skipped=stats.get("incomplete_runs", 0), runs_with_task_rows=len(runs),
                participants=d[id_col].nunique(), participants_with_complete_run=complete.index.get_level_values(0).nunique(),
                participants_with_several_runs=int((d.groupby(id_col)["run"].nunique() > 1).sum()))


def run_qc_table(rows: list, d: pd.DataFrame, id_col: str) -> pd.DataFrame:
    """Per-run quality measures, keyed like the trial files (participant, session, run_index)."""
    q = pd.DataFrame(rows)
    if q.empty:
        return q
    order = d[[id_col, "run", "run_index"]].drop_duplicates().rename(columns={id_col: "participant"})
    q = q.merge(order, on=["participant", "run"], how="left")
    return q.drop(columns="run")


def write_task(out: Path, task: str, fname: str, s1: pd.DataFrame, s2: pd.DataFrame, id_col: str) -> list:
    pool = retest_pool(s1, s2, id_col)
    for s, d in ((1, s1), (2, s2)):
        p = out / task / f"s{s}" / fname
        p.parent.mkdir(parents=True, exist_ok=True)
        # exact run timestamps are used only to order runs and to compute the retest interval
        tidy(d[d[id_col].isin(pool)].drop(columns=["run"])).to_csv(p, index=False)
    print(f"{task}: retest pool = {len(pool)} participants")
    return pool


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--task", choices=list(TASKS) + ["all"], default="all")
    args = ap.parse_args()
    raw, out = Path(args.raw_root), Path(args.out)
    todo = TASKS if args.task == "all" else (args.task,)
    intervals: list = []
    inventory: list = []
    run_qc: list = []
    pools: dict = {}
    spec = {"risk": (risk_session, "data.csv", "subject", 240), "pit": (pit_session, "pgng.csv", "subject", 240),
            "twostep": (twostep_session, "twostep_trials.csv", "participant_ID", 200)}
    for task in todo:
        fn, fname, id_col, expected = spec[task]
        sessions, file_runs = [], []
        for s in (1, 2):
            stats: dict = {}
            d = fn(raw / task / f"s{s}", s, stats=stats)
            sessions.append(d)
            file_runs.append(stats.get("file_runs", []))
            inventory.append(inventory_row(task, s, d, id_col, expected, stats))
            run_qc.append(run_qc_table(stats.get("qc_rows", []), d, id_col))
        pools[task] = write_task(out, task, fname, sessions[0], sessions[1], id_col)
        iv = interval_days(file_runs[0], file_runs[1])
        intervals.append(pd.DataFrame({"task": task, "participant": iv.index, "interval_days": iv.values,
                                       "in_retest_pool": iv.index.isin(pools[task])}))
    pd.DataFrame(inventory).to_csv(out / "raw_inventory.csv", index=False)
    qc = pd.concat([r for r in run_qc if len(r)], ignore_index=True)
    qc = qc[[p in set(pools[t]) for t, p in zip(qc["task"], qc["participant"])]]
    qc.to_csv(out / "raw_run_qc.csv", index=False)
    pd.concat(intervals, ignore_index=True).to_csv(out / "retest_interval_days.csv", index=False)


if __name__ == "__main__":
    main()
