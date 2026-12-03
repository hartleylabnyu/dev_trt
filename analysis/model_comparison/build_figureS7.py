#!/usr/bin/env python3
"""Rebuild Figure S7 from saved Julia EM/LOSO and recovery results.

No fitting is performed. All 18 candidates, their exact saved subject identities,
and every model's recovery parameters are required. See README.md for provenance.
"""
from pathlib import Path
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "outputs" / "figures"
INPUTS = HERE / "inputs"
SELECTED = {"RISK": "m9", "PIT": "M3", "Two-step": "TS-freedecay"}
# figure rows are labelled by parameters only (model names stay in the CSV)
PLABEL = {  # manuscript notation (matplotlib mathtext)
    "m1": r"$\beta,\ \eta$",
    "m2": r"$\beta,\ \eta_{reward},\ \eta_{no\ reward}$",
    "m3": r"$\beta,\ \eta_{reward},\ \eta_{no\ reward},\ Q_0$",
    "m6": r"$\beta$, 4 $\eta$ (choice $\times$ outcome)",
    "m7": r"$\beta,\ \eta_{confirm},\ \eta_{disconfirm}$",
    "m8": r"$\beta$, 4 $\eta$ (choice $\times$ outcome), $Q_0$",
    "m9": r"$\beta,\ \eta_{confirm},\ \eta_{disconfirm},\ Q_0$",
    "M1": r"$\beta,\ \eta$",
    "M2": r"$\beta$, one $\tau$, $\eta$",
    "M3": r"$\beta,\ \tau_{gain},\ \tau_{loss},\ \eta$",
    "M4": r"$\beta_{gain},\ \beta_{loss},\ \tau_{gain},\ \tau_{loss},\ \eta$",
    "M5": r"$\beta,\ \tau_{gain},\ \tau_{loss},\ \eta_{gain},\ \eta_{loss}$",
    "M6": r"$\beta_{gain},\ \beta_{loss},\ \tau_{gain},\ \tau_{loss},\ \eta_{gain},\ \eta_{loss}$",
    "TS-freedecay": r"$\eta,\ \varphi,\ \beta_{MB},\ \beta_{MF},\ \beta_2,\ \beta_c$",
    "TS-fixlam": r"$\eta$ (= forgetting), $\beta_{MB},\ \beta_{MF},\ \beta_2,\ \beta_c$",
    "TS-freelam": r"$\eta,\ \lambda,\ \beta_{MB},\ \beta_{MF},\ \beta_2,\ \beta_c$",
    "TS-splitrate": r"$\eta_1,\ \eta_2,\ \beta_{MB},\ \beta_{MF},\ \beta_2,\ \beta_c$",
    "TS-MF": r"$\eta,\ \beta_{MF},\ \beta_2,\ \beta_c$ (no $\beta_{MB}$)",
    "TS-fixlam, no decay": r"$\eta,\ \beta_{MB},\ \beta_{MF},\ \beta_2,\ \beta_c$ (no forgetting)",
}
CLABEL = {
    "b1": r"$\beta$", "b2": r"$\beta_{loss}$", "b3": r"$\tau_{gain}$", "b4": r"$\tau_{loss}$", "tau": r"$\tau$",
    "a1": r"$\eta_1$", "a2": r"$\eta_2$", "a3": r"$\eta_3$", "a4": r"$\eta_4$",
    "a_conf": r"$\eta_{confirm}$", "a_disc": r"$\eta_{disconfirm}$", "q0": r"$Q_0$",
    "alpha1": r"$\eta$", "alpha2": r"$\eta_2$", "decay": r"$\varphi$", "beta1m": r"$\beta_{MB}$",
    "beta1t": r"$\beta_{MF}$", "beta2": r"$\beta_2$", "betac": r"$\beta_c$", "lambda": r"$\lambda$",
}
PIT_CLABEL = {"a1": r"$\eta$ ($\eta_{gain}$)", "a2": r"$\eta_{loss}$", "b1": r"$\beta$ ($\beta_{gain}$)"}


# These are the native parameter columns in the saved Julia recovery files.
RISK_PARAMS = {
    "m1": ["b1", "a1"], "m2": ["b1", "a_rew", "a_norew"],
    "m3": ["b1", "a_rew", "a_norew", "q0"],
    "m6": ["b1", "a1", "a2", "a3", "a4"],
    "m7": ["b1", "a_conf", "a_disc"],
    "m8": ["b1", "a1", "a2", "a3", "a4", "q0"],
    "m9": ["b1", "a_conf", "a_disc", "q0"],
}
PIT_PARAMS = {
    "M1": ["b1", "a1"], "M2": ["b1", "tau", "a1"],
    "M3": ["b1", "b3", "b4", "a1"], "M4": ["b1", "b2", "b3", "b4", "a1"],
    "M5": ["b1", "b3", "b4", "a1", "a2"],
    "M6": ["b1", "b2", "b3", "b4", "a1", "a2"],
}
TS_PARAMS = {
    "TS-MF": ["alpha1", "beta1t", "beta2", "betac"],
    "TS-fixlam": ["alpha1", "beta1m", "beta1t", "beta2", "betac"],
    "TS-freelam": ["alpha1", "lambda", "beta1m", "beta1t", "beta2", "betac"],
    "TS-splitrate": ["alpha1", "alpha2", "beta1m", "beta1t", "beta2", "betac"],
    "TS-freedecay": ["alpha1", "decay", "beta1m", "beta1t", "beta2", "betac"],
}
expected = pd.read_csv(HERE / "expected_subjects.csv")
if set(expected.task) != {"RISK", "PIT", "Two-step"}:
    raise ValueError("Expected subject table must contain exactly the three tasks")
SUBJECTS = {}
for task, n in [("RISK", 159), ("PIT", 151), ("Two-step", 141)]:
    ids = expected.loc[expected.task == task, "subject"]
    if ids.isna().any() or ids.duplicated().any() or len(ids) != n:
        raise ValueError(f"Invalid expected subject set for {task}")
    SUBJECTS[task] = set(ids)


def read_subjects(path, task):
    d = pd.read_csv(path)
    ids = d["subject"]
    if ids.isna().any() or ids.duplicated().any() or set(ids) != SUBJECTS[task]:
        raise ValueError(f"{path}: expected exact {task} subject set ({len(SUBJECTS[task])})")
    return d.set_index("subject")


def recovery(path, task, params):
    d = read_subjects(path, task)
    means = {c[:-5] for c in d.columns if c.endswith("_mean")}
    recovered = {c[:-10] for c in d.columns if c.endswith("_recovered")}
    if means != set(params) or recovered != set(params):
        raise ValueError(f"{path}: unexpected or missing recovery parameters")
    out = {}
    for p in params:
        x, y = d[p + "_mean"].to_numpy(), d[p + "_recovered"].to_numpy()
        if not np.isfinite(x).all() or not np.isfinite(y).all():
            raise ValueError(f"{path}: nonfinite recovery values for {p}")
        if np.std(x) == 0 or np.std(y) == 0:
            raise ValueError(f"{path}: undefined recovery correlation for {p}")
        r = float(np.corrcoef(x, y)[0, 1])
        if not np.isfinite(r):
            raise ValueError(f"{path}: nonfinite recovery correlation for {p}")
        out[{"a_rew": "a1", "a_norew": "a2"}.get(p, p)] = r
    return out


def loso_table(task, files, params):
    if set(files) != set(params):
        raise ValueError(f"{task}: incomplete candidate set")
    series = {}
    for model, (filename, score) in files.items():
        d = read_subjects(INPUTS / filename, task)
        values = d[score]
        if not np.isfinite(values.to_numpy()).all():
            raise ValueError(f"{filename}: nonfinite held-out scores")
        series[model] = values
    # Alignment is by subject identity. Every vector was already required to have
    # the identical full set; no intersection, dropping or filling is permitted.
    L = pd.DataFrame(series)
    if L.isna().any().any():
        raise ValueError(f"{task}: mismatched held-out score vectors")
    total = L.sum(); best = total.idxmin()
    return pd.DataFrame([
        dict(model=m, loso_total=total[m], loso_diff=total[m] - total[best],
             loso_se=(L[m] - L[best]).std(ddof=1) * np.sqrt(len(L)),
             n_subjects=len(L)) for m in L.columns
    ])


risk_files = {m: (f"risk/{m}_loso_s1.csv", "negloglik") for m in RISK_PARAMS}
pit_files = {m: (f"pit/pit_{m.lower()}_loocv_s1.csv", "heldout_loglik") for m in PIT_PARAMS}
ts_files = {m: (f"twostep/ts_{m[3:]}_loocv_s1.csv",
                 "heldout_negloglik" if m == "TS-freedecay" else "heldout_loglik")
            for m in TS_PARAMS}
ts_files["TS-MF"] = ("twostep/ts_mf_loocv_s1.csv", "heldout_loglik")
risk = loso_table("RISK", risk_files, RISK_PARAMS)
pit = loso_table("PIT", pit_files, PIT_PARAMS)
ts = loso_table("Two-step", ts_files, TS_PARAMS)
risk["params"] = risk.model.map({
    "m1": "b1, a1", "m2": "b1, a1, a2", "m3": "b1, a1, a2, q0",
    "m6": "b1, a1-a4", "m7": "b1, a_conf, a_disc", "m8": "b1, a1-a4, q0",
    "m9": "b1, a_conf, a_disc, q0"})
pit["params"] = pit.model.map({m: ", ".join(p) for m, p in PIT_PARAMS.items()})
ts["params"] = ts.model.map({
    "TS-freedecay": "free forgetting rate", "TS-fixlam": "forgetting = alpha1",
    "TS-freelam": "TS-fixlam + free lambda", "TS-splitrate": "TS-fixlam, 2 alphas",
    "TS-MF": "no model-based term"})
risk_rec = {m: recovery(INPUTS / f"risk/{m}_recovery.csv", "RISK", p)
            for m, p in RISK_PARAMS.items()}
pit_recovery_files = {
    "M1": "pit_m1_recovery.csv", "M2": "pit_m2_recovery.csv",
    "M3": "pit_m3_recovery_fromfits.csv", "M4": "pit_m4_classic_recovery.csv",
    "M5": "pit_m5_recovery_fromfits.csv", "M6": "pit_m6_recovery_fromfits.csv"}
pit_rec = {m: recovery(INPUTS / "pit" / pit_recovery_files[m], "PIT", p)
           for m, p in PIT_PARAMS.items()}
ts_rec = {m: recovery(INPUTS / f"twostep/ts_{m[3:].lower()}_recovery.csv", "Two-step", p)
          for m, p in TS_PARAMS.items()}

tasks = [("RISK", risk, risk_rec), ("PIT", pit, pit_rec), ("Two-step", ts, ts_rec)]
TASKNAME = {"RISK": "Valence asymmetry task", "PIT": "Pavlovian bias task", "Two-step": "Model-based/model-free task"}
rows = []
for name, df, rec in tasks:
    df = df.sort_values("loso_diff").reset_index(drop=True)
    df["rank"] = np.arange(1, len(df) + 1)
    for _, r in df.iterrows():
        rr = rec[r["model"]]
        rows.append(dict(task=name, model=r["model"], selected_for_paper=r["model"] == SELECTED[name],
                         params=r["params"], cv_rank=r["rank"], n_subjects=r["n_subjects"],
                         loso_neg_loglik_total=round(r["loso_total"], 1), diff_vs_best=round(r["loso_diff"], 1),
                         diff_se=round(r["loso_se"], 1),
                         recovery_r="; ".join(f"{k} {v:.2f}" for k, v in rr.items()),
                         recovery_min=round(min(rr.values()), 2),
                         recovery_mean=round(float(np.mean(list(rr.values()))), 2)))
table = pd.DataFrame(rows)
if len(table) != 18 or table.isna().any().any():
    raise ValueError("Figure S7 requires all 18 complete candidate rows")
OUT.mkdir(parents=True, exist_ok=True)
table.to_csv(OUT / "figureS7_model_comparison.csv", index=False)
print(table.drop(columns=["params"]).to_string(index=False))

# ------------------------------------------------------------------ figure
param_order = {
    "RISK": ["b1", "b2", "a1", "a2", "a3", "a4", "a_conf", "a_disc", "q0"],
    "PIT": ["b1", "b2", "b3", "b4", "tau", "a1", "a2"],
    "Two-step": ["alpha1", "alpha2", "decay", "beta1m", "beta1t", "beta2", "betac", "lambda"],
}
BLUE, ORANGE = "#4a6fa5", "#d9822b"
fig = plt.figure(figsize=(19, 17))
heights = [len(risk) + 1.2, len(pit) + 1.2, len(ts) + 1.2]
outer = fig.add_gridspec(3, 1, height_ratios=heights, hspace=0.42)
cmap = plt.get_cmap("RdYlBu"); cmap.set_bad("#eeeeee")
for k, (name, df, rec) in enumerate(tasks):
    df = df.sort_values("loso_diff").reset_index(drop=True)
    sel = SELECTED[name]
    inner = outer[k].subgridspec(1, 2, width_ratios=[1.0, 1.25], wspace=0.2)
    ax1 = fig.add_subplot(inner[0]); ax2 = fig.add_subplot(inner[1])
    y = np.arange(len(df))
    colors = [ORANGE if m == sel else BLUE for m in df["model"]]
    ax1.barh(y, df["loso_diff"], xerr=df["loso_se"], color=colors, alpha=0.9, error_kw=dict(lw=1.2, capsize=3))
    labels = [("\u2605 " if m == sel else "") + PLABEL[m] for m in df["model"]]
    ax1.set_yticks(y); ax1.set_yticklabels(labels, fontsize=14)
    for lab, m in zip(ax1.get_yticklabels(), df["model"]):
        if m == sel:
            lab.set_fontweight("bold")
    ax1.invert_yaxis(); ax1.tick_params(axis="x", labelsize=12)
    ax1.set_xlim(0, (df["loso_diff"] + df["loso_se"]).max() * 1.15 + 1)
    ax1.set_title(TASKNAME[name], loc="left", fontsize=17, fontweight="bold")
    for yi, v, se in zip(y, df["loso_diff"], df["loso_se"]):
        ax1.text(v + se, yi, f"  {v:.0f}" if v else "  best", va="center", ha="left", fontsize=12.5)
    cols = [c for c in param_order[name] if any(c in rec.get(m, {}) for m in df["model"])]
    M = np.full((len(df), len(cols)), np.nan)
    for i, m in enumerate(df["model"]):
        for j, c in enumerate(cols):
            if c in rec.get(m, {}):
                M[i, j] = rec[m][c]
    im = ax2.imshow(np.ma.masked_invalid(M), aspect="auto", cmap=cmap, vmin=0.2, vmax=1.0)
    ax2.set_xticks(range(len(cols))); ax2.set_xticklabels([(PIT_CLABEL if name == "PIT" else {}).get(c, CLABEL[c]) for c in cols], fontsize=15)
    ax2.set_yticks([]); ax2.xaxis.tick_top()
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            if np.isfinite(M[i, j]):
                ax2.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=13.5,
                         color="white" if M[i, j] < 0.45 else "black")
        if not np.isfinite(M[i]).any():
            ax2.text((len(cols) - 1) / 2, i, "not available", ha="center", va="center", fontsize=12, color="#555555", style="italic")
    si = list(df["model"]).index(sel)
    ax2.add_patch(Rectangle((-0.5, si - 0.5), len(cols), 1, fill=False, ec=ORANGE, lw=3, clip_on=False))
    cb = fig.colorbar(im, ax=ax2, fraction=0.025, pad=0.01); cb.set_label("r", fontsize=13); cb.ax.tick_params(labelsize=12)
CAPTION = (
    "Figure. Model comparison and parameter recovery for the three tasks (session 1). Left: leave-one-subject-out "
    "cross-validation. Bars show each model's held-out negative log-likelihood relative to the best-fitting model "
    "(lower is better); lines show the standard error of the paired per-participant difference. Right: parameter recovery, "
    "the correlation between each participant's fitted parameter value and the value recovered when the model is refit to "
    "data simulated from those fitted values; rows are in the same order as the bars. Rows are labelled by the free "
    "parameters of each model, and the model used in the paper is marked with a star and highlighted in orange. "
    "RISK: \u03b2, inverse temperature; Q0, initial value; \u03b7, learning rate; \u03b7_confirm and \u03b7_disconfirm, learning rates "
    "for outcomes that confirmed or disconfirmed the choice; \u03b7_reward and \u03b7_no reward, learning rates after reward and "
    "no reward; \"4 \u03b7\" models have a separate rate for each combination of choice (risky/safe) and outcome (reward/no reward), "
    "shown as \u03b7\u2081\u2013\u03b7\u2084 in the right panel (in the two-rate models, \u03b7\u2081 and \u03b7\u2082 are the reward and no-reward rates). "
    "Models with a choice-kernel term are not shown. "
    "PIT: \u03c4_gain and \u03c4_loss, go bias in gain and loss contexts (\"one \u03c4\", a single bias for both); \u03b2_gain, \u03b2_loss and "
    "\u03b7_gain, \u03b7_loss, inverse temperature and learning rate in gain and loss contexts (in the right panel, \u03b2 and \u03b7 are the "
    "gain-context values in models that split them and the single value otherwise). "
    "Two-step: \u03b7, learning rate; \u03c6, forgetting rate (in the second row, forgetting equals \u03b7); \u03b2_MF and \u03b2_MB, "
    "sensitivity to model-free and model-based values; \u03b2_2, second-step inverse temperature; \u03b2_c, first-step "
    "perseveration; \u03bb, eligibility trace (third row); \u03b7\u2081 and \u03b7\u2082, separate learning rates for the first and second "
    "step (fourth row); the last row has no model-based term."
)
open(os.path.join(OUT, f"figureS7_model_comparison_caption.txt"), "w").write(CAPTION + "\n")
fig.savefig(os.path.join(OUT, f"figureS7_model_comparison.png"), dpi=200, bbox_inches="tight")
fig.savefig(os.path.join(OUT, f"figureS7_model_comparison.pdf"), bbox_inches="tight")
print("saved")
