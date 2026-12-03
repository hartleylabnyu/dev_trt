#!/usr/bin/env python3
"""Aggregate demographics of the 183 analyzed participants (gender by age group, race, Hispanic ethnicity), as reported in the Methods and Figure 1.

The numbers come from the study's registration export. That export also holds names, dates of birth and contact details,
so it is NOT part of the repository and this script never writes a participant-level table: it reads only the columns
"Participant ID", "Gender", "Race" and "Hispanic", keeps the 183 distinct participants analyzed in at least one task (those of
``data/analysis_ready/age_study_baseline.csv``), and writes the counts and percentages that the manuscript prints to
``analysis/manuscript/tables/demographics_summary.csv``.

    python analysis/data_prep/export_demographics.py --registration /path/to/demographics.csv

Without the export the committed summary table is used by ``analysis/manuscript/verify_manuscript_values.py``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
GROUPS = ["Children (10-12)", "Adolescents (13-17)", "Adults (18-25)"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--registration", required=True, help="registration export (contains personal data; stays outside the repository)")
    ap.add_argument("--repo-root", default=str(REPO))
    args = ap.parse_args()
    repo = Path(args.repo_root)

    dem = pd.read_csv(args.registration, usecols=["Participant ID", "Gender", "Race", "Hispanic"]).rename(
        columns={"Participant ID": "participant", "Gender": "gender", "Race": "race", "Hispanic": "hispanic"})
    age = pd.read_csv(repo / "data" / "analysis_ready" / "age_study_baseline.csv", usecols=["participant", "age"]).drop_duplicates("participant")
    pool = age.merge(dem.drop_duplicates("participant"), on="participant", how="left")
    missing = pool[pool[["gender", "race", "hispanic"]].isna().any(axis=1)]["participant"].tolist()
    if missing:
        raise SystemExit(f"No complete registration record for participants {missing}")
    pool["age_group"] = np.where(pool["age"] < 13, GROUPS[0], np.where(pool["age"] < 18, GROUPS[1], GROUPS[2]))

    n = len(pool)
    rows = []
    for g in GROUPS:
        sub = pool[pool["age_group"] == g]
        rows.append(dict(section="age group", group=g, category="participants", n=len(sub), percent=100 * len(sub) / n))
        for cat, k in sub["gender"].value_counts().items():
            rows.append(dict(section="gender", group=g, category=cat, n=int(k), percent=100 * k / len(sub)))
    for cat, k in pool["race"].value_counts().items():
        rows.append(dict(section="race", group="all", category=cat, n=int(k), percent=100 * k / n))
    for cat, k in pool["hispanic"].value_counts().items():
        rows.append(dict(section="hispanic", group="all", category=cat, n=int(k), percent=100 * k / n))
    out = pd.DataFrame(rows)
    out["percent"] = out["percent"].round(1)
    dest = repo / "analysis" / "manuscript" / "tables" / "demographics_summary.csv"
    dest.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(dest, index=False)
    # Figure 1 needs the age-by-gender distribution, not participant records.
    # Publish only yearly aggregate counts, using session-1 ages for the
    # same 183 participants as the manuscript's demographic summary.
    pool["age_year"] = np.floor(pool["age"]).astype(int)
    counts = pool.groupby(["age_year", "gender"]).size().rename("n").reset_index()
    if int(counts.n.sum()) != 183 or not counts.age_year.between(10, 25).all():
        raise ValueError("Figure 1 must cover the 183 analyzed participants aged 10–25")
    counts.to_csv(dest.with_name("age_gender_counts.csv"), index=False)
    print(out.to_string(index=False))
    print(f"\nWrote {len(out)} aggregate rows to {dest} (N = {n}); no participant-level data were written.")


if __name__ == "__main__":
    main()
