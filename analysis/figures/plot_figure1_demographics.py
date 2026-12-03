#!/usr/bin/env python3
"""Figure 1 from aggregate yearly age × registration-gender counts.

Rebuild the aggregate input with analysis/data_prep/export_demographics.py.
No names, contact details, dates of birth or participant IDs enter this plot.
This redraw preserves the manuscript's distributions and age-group cutoffs;
the original editable plotting source was not retained.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def main():
    source = ROOT / "analysis/manuscript/tables/age_gender_counts.csv"
    d = pd.read_csv(source)
    if d.duplicated(["age_year", "gender"]).any() or not np.isfinite(d.n).all():
        raise ValueError("Invalid or duplicate age/gender counts")
    if not d.gender.isin(["Female", "Male", "Other"]).all() or not d.age_year.between(10, 25).all():
        raise ValueError("Unexpected gender or age category")
    if (d.n <= 0).any() or not (d.n == d.n.astype(int)).all() or d.n.sum() != 161:
        raise ValueError("Figure 1 requires 161 participants with positive integer counts")
    grouped = d.assign(group=pd.cut(d.age_year, [9, 12, 17, 25], labels=["Children (10-12)", "Adolescents (13-17)", "Adults (18-25)"]))
    observed = grouped.groupby(["group", "gender"], observed=True).n.sum().sort_index()
    ref = pd.read_csv(ROOT / "analysis/manuscript/tables/demographics_summary.csv")
    expected = ref[ref.section == "gender"].set_index(["group", "category"]).n.sort_index()
    if observed.to_dict() != expected.to_dict():
        raise ValueError("Age-by-gender counts disagree with manuscript demographics")
    years = np.arange(10, 26)
    tab = d.pivot(index="age_year", columns="gender", values="n").reindex(years).fillna(0)
    fig, ax = plt.subplots(figsize=(8, 4))
    bottom = np.zeros(len(years))
    for gender, color in [("Female", "#e79a99"), ("Male", "#699fca"), ("Other", "#b1a6c5")]:
        values = tab[gender].to_numpy()
        ax.bar(years, values, bottom=bottom, color=color, label=gender, width=.85)
        bottom += values
    for cutoff in (12.5, 17.5):
        ax.axvline(cutoff, color=".35", linestyle="--", linewidth=1)
    ax.set(xlabel="Age at Session 1 (years)", ylabel="Participants", xticks=years)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(title="Registered gender", frameon=False)
    fig.tight_layout()
    out = ROOT / "outputs/figures"
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg", "pdf"):
        fig.savefig(out / f"figure1_age_gender.{ext}", dpi=300)
    print(f"Figure 1: {int(d.n.sum())} participants; group/gender counts match")


if __name__ == "__main__":
    main()
