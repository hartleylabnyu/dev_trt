#!/usr/bin/env python3
"""Export common study-baseline ages for Figures 3–5 from first-risk records.

The shipped RISK retest cohort does not contain every PIT/two-step participant.
Optionally supply first-risk completion metadata exports (not distributed) to cover the additional
participants. Only pseudonymous participant IDs, age and source category are saved.
Session 1 is treated as a common study baseline across tasks. For participants without a risk record, use the concordant age
from their other Session-1 tasks and label that source explicitly.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--metadata", nargs="+", required=True, type=Path)
    args = ap.parse_args()
    risk = pd.read_csv(ROOT / "data/behavioral/risk/s1/data.csv", usecols=["subject", "age"])
    risk = risk.drop_duplicates("subject").rename(columns={"subject": "participant"}).set_index("participant").age
    ids = set(risk.index)
    for task in ("pit", "twostep"):
        ids.update(pd.read_csv(ROOT / f"data/analysis_ready/age_session1_{task}.csv").participant)
    parts = [pd.read_csv(p, usecols=["participantId", "age", "session_date"]) for p in args.metadata]
    meta = pd.concat(parts, ignore_index=True).rename(columns={"participantId": "participant"})
    meta["session_date"] = pd.to_datetime(meta.session_date, format="mixed")
    meta = meta.dropna(subset=["participant", "age", "session_date"])
    meta = meta.sort_values("session_date").drop_duplicates("participant").set_index("participant").age
    # The available completion records agree with every overlapping trial-file
    # baseline. Do not silently apply a different age if future exports disagree.
    overlap = risk.index.intersection(meta.index)
    np.testing.assert_array_equal(risk.loc[overlap], meta.loc[overlap])
    out = pd.DataFrame({"participant": sorted(ids)}).set_index("participant")
    out["age"] = risk.reindex(out.index).combine_first(meta.reindex(out.index))
    out["source"] = np.where(out.index.isin(risk.index), "first-risk trial data", "first-risk completion metadata")
    for participant in out.index[out.age.isna()]:
        available = []
        for task in ("pit", "twostep"):
            ages = pd.read_csv(ROOT / f"data/analysis_ready/age_session1_{task}.csv")
            available.extend(ages.loc[ages.participant == participant, "age"].dropna().tolist())
        if available:
            if len(set(available)) != 1:
                raise ValueError(f"Conflicting Session-1 ages without a risk baseline: {participant}")
            out.loc[participant, "age"] = available[0]
            out.loc[participant, "source"] = "concordant other-task Session 1 (risk absent)"
    out.loc[out.age.isna(), "source"] = "UNRESOLVED: no first-risk record"
    known = out.age.dropna()
    if not np.isfinite(known).all() or not known.between(10, 25).all():
        raise ValueError("Common study-baseline ages must be finite and between 10 and 25")
    destination = ROOT / "data/analysis_ready/age_study_baseline.csv"
    out.to_csv(destination)
    missing = out.index[out.age.isna()].tolist()
    print(f"Common first-risk baseline: {len(out)-len(missing)}/{len(out)} known; unresolved IDs: {missing}")
    return int(bool(missing))


if __name__ == "__main__":
    raise SystemExit(main())
