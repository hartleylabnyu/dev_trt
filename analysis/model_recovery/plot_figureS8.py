"""Supplementary Figure S8: model recovery (BIC selections and mean BIC/AIC gaps), 180 mm wide.

Reads results/criteria_scores.csv and results/cohort_outcomes.csv; writes outputs/figures/figure_s8_model_recovery.*"""
import ast
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, PowerNorm
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd
from PIL import Image

here = Path(__file__).resolve().parent
root = here.parents[1]
out = root / "outputs" / "figures"
out.mkdir(parents=True, exist_ok=True)
results = here / "results"
source = ast.parse((root / "analysis" / "model_comparison" / "build_figureS7.py").read_text())
labels = ast.literal_eval(next(node.value for node in source.body
                               if isinstance(node, ast.Assign)
                               and any(isinstance(t, ast.Name) and t.id == "PLABEL" for t in node.targets)))
models_by_task = {
    "risk": ("Valence asymmetry (RISK)", ["m1", "m2", "m3", "m6", "m7", "m8", "m9"], "m9"),
    "pit": ("Pavlovian bias (PIT)", ["M1", "M2", "M3", "M4", "M5", "M6"], "M3"),
    "twostep": ("Model-based/model-free (two-step)", ["TS-freedecay", "TS-fixlam", "TS-freelam", "TS-splitrate", "TS-MF"], "TS-freedecay"),
}
scores = pd.read_csv(results / "criteria_scores.csv")
outcomes = pd.read_csv(results / "cohort_outcomes.csv")
assert len(outcomes) == 540 and outcomes.groupby(["task","generator"]).size().eq(30).all()
assert set(outcomes.status) <= {"resolved","unresolved"}
counts = outcomes.assign(
    result=outcomes.dataset_selected.replace({"unresolved":"Unresolved","ambiguous_tie":"Tie"})
).groupby(["task","generator","result"]).size().rename("datasets").reset_index().rename(
    columns={"generator":"generating_model","result":"selected_model_or_status"})
assert not scores.duplicated(["cohort", "candidate"]).any()
groups = scores.groupby("cohort")
for criterion in ("bic", "aic"):
    scores[criterion+"_gap"] = (scores[criterion] - groups[criterion].transform("min")) / scores.subjects
means = scores.groupby(["task","generator","candidate"])[["bic_gap","aic_gap"]].mean()
means.to_csv(here / "results" / "recovery_bic_aic_mean_gaps.csv")
assert set(scores.cohort) == set(outcomes.loc[outcomes.status.eq("resolved"),"cohort_index"])
count_norm = Normalize(0, 30)
gap_norm = PowerNorm(.5, vmin=0, vmax=means.to_numpy().max())
plt.rcParams.update({"svg.fonttype": "none", "pdf.fonttype": 42,
                     "font.family": "DejaVu Sans", "mathtext.fontset": "dejavusans"})
fig = plt.figure(figsize=(180/25.4, 236/25.4), facecolor="white")
grid = fig.add_gridspec(3, 3, left=.292, right=.985, top=.91, bottom=.177,
                       wspace=.12, hspace=1.50, height_ratios=[7, 6, 5])
titles = ["A   BIC selections", "B   Mean BIC gap", "C   Mean AIC gap"]
fig.text(.013, .508, "Generating model", rotation=90, va="center", ha="center", fontsize=8)
fig.text(.639, .984, "Fitted model", ha="center", fontsize=8)
highlight = "#a84312"

# Keep the S7 parameter notation, dropping explanatory phrases on the narrower x-axis.
column_labels = {
    model: label.replace(" (choice × outcome)", "").replace(" (= forgetting)", "")
                .split(" (no ")[0]
    for model, label in labels.items()
}

for row, (task, (name, models, selected)) in enumerate(models_by_task.items()):
    bc = counts[counts.task == task].pivot(index="generating_model",
        columns="selected_model_or_status", values="datasets").fillna(0)
    bc = bc.reindex(index=models, columns=models + ["Unresolved"], fill_value=0)
    assert bc.sum(axis=1).eq(30).all()
    best = scores[(scores.task == task) & scores.bic_gap.eq(0)]
    assert not best.cohort.duplicated().any()
    aligned = best.groupby(["generator", "candidate"]).size().reindex(
        pd.MultiIndex.from_product([models, models]), fill_value=0)
    assert np.array_equal(aligned.to_numpy().reshape(len(models), -1), bc.loc[:, models])
    matrices = [bc.to_numpy()] + [means.loc[task, key].unstack().loc[models, models].to_numpy()
                                 for key in ("bic_gap", "aic_gap")]
    for col, matrix in enumerate(matrices):
        ax = fig.add_subplot(grid[row, col])
        ax.set(xlim=(0, matrix.shape[1]), ylim=(len(models), 0))
        if row == 0:
            ax.text(0, 1.32, titles[col], transform=ax.transAxes, fontsize=9,
                    weight="bold", color="#17283b")
        if col == 0:
            ax.set_title(name, loc="left", pad=5, fontsize=8.4, color="#17283b")
        cand = [column_labels[m] for m in models] + (["Unresolved"] if col == 0 else [])
        row_labels = [
            f"{'★ ' if m == selected else ''}{labels[m]}" for m in models
        ]
        ax.set_xticks(np.arange(len(cand))+.5, cand, fontsize=6.6,
                      rotation=60, ha="right", rotation_mode="anchor")
        ax.set_yticks(np.arange(len(models))+.5, row_labels if col == 0 else [], fontsize=6.9)
        ax.tick_params(length=0, pad=3)
        idx = models.index(selected)
        ax.get_xticklabels()[idx].set(color=highlight, weight="bold")
        if col == 0:
            ax.get_yticklabels()[idx].set(color=highlight, weight="bold")
        for spine in ax.spines.values():
            spine.set_visible(False)
        for i, values in enumerate(matrix):
            for j, val in enumerate(values):
                unresolved = col == 0 and j == len(models)
                amount = (count_norm if col == 0 else gap_norm)(val)
                color = ("#e7e8eb" if unresolved else plt.cm.Blues(amount))
                ax.add_patch(Rectangle((j, i), 1, 1, facecolor=color, edgecolor="white", linewidth=.42))
                label = str(int(val)) if col == 0 else ("0" if val == 0 else "<.01" if val < .01 else f"{val:.1f}" if val >= 10 else f"{val:.2f}")
                ax.text(j+.5, i+.5, label, ha="center", va="center", fontsize=5.8,
                        color="white" if amount > .65 and not unresolved else "#17283b")
            ax.add_patch(Rectangle((i+.016, i+.016), .968, .968, fill=False,
                                   edgecolor="#33465a", linewidth=.6))
        ax.add_patch(Rectangle((.014, idx+.026), matrix.shape[1]-.028, .948,
                               fill=False, edgecolor=highlight, linewidth=1.05, zorder=5))

def color_key(box, norm, ticks, label):
    ax = fig.add_axes(box)
    bar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=plt.cm.Blues),
                       cax=ax, orientation="horizontal", ticks=ticks)
    bar.ax.tick_params(labelsize=6.5, length=2, pad=2)
    bar.outline.set_linewidth(.4)
    bar.set_label(label, fontsize=7, labelpad=2)

color_key([.558, .037, .389, .008], gap_norm, [0, 5, 10, 25, 50],
          "Mean score gap per participant")
for ext in ("pdf", "svg", "png"):
    fig.savefig(out / f"figure_s8_model_recovery.{ext}", facecolor="white", dpi=600)
png = out / "figure_s8_model_recovery.png"
with Image.open(png) as im:
    rgb = im.convert("RGB")
rgb.save(png, dpi=(600, 600))
