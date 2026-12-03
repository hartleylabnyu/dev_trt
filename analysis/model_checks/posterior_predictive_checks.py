#!/usr/bin/env python3
"""Posterior predictive checks of the three joint models (Supplementary Figures S4-S6).

Each participant's observed trials are replayed through the model with that participant's posterior-mean,
session-specific parameters (``task_models.py``, verified against Stan by ``verify_models_against_stan.py``); the model's
probability of each observed response, given the history, is compared with the observed responses.

    S4  valence asymmetry (RISK)   p(Risky) by exposure and reward probability; participant x probability means
    S5  Pavlovian bias (PIT)       p(Go) by exposure and trial type (GW, NGW, GAL, NGAL); participant x trial-type means
    S6  model-based / model-free   first-step stays by prior reward and transition; participant-level stays by transition

Usage (from the repository root; the newest joint fit of each task in data/parameter_estimates/ is used):
    python analysis/model_checks/posterior_predictive_checks.py --task all
Writes outputs/figures/figS{4,5,6}_*_ppc.{png,pdf} and analysis/model_checks/results/ppc_summary.csv.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402
from scipy import stats  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "analysis" / "data_prep"))
import task_models as tm  # noqa: E402
import trial_data as td  # noqa: E402

STEMS = {"risk": "rstd_m9_sh", "pit": "pgng_m3_sh", "twostep": "twostep_freeforget"}
MIN_SUBJECTS = 20     # group-curve points represented by fewer participants are omitted
GREY = "#606060"


def latest_joint_fit(task: str, repo: Path, tag: str = "samp10k"):
    d = repo / "data" / "parameter_estimates" / task
    summ = sorted(d.glob(f"{STEMS[task]}_{tag}_summary_*.tsv"), key=lambda p: p.name.split("_")[-2] + p.name.split("_")[-1])
    if not summ:
        raise FileNotFoundError(f"no joint fit of {task} in {d}")
    s = summ[-1]
    subj = Path(str(s).replace("_summary_", "_subjects_").replace(".tsv", ".csv"))
    return s, subj


def participant_means(task: str, repo: Path):
    """dict[(participant, session)] -> parameter tuple (posterior means of the joint fit) and the fit's file name."""
    summ_path, subj_path = latest_joint_fit(task, repo)
    summ = pd.read_csv(summ_path, sep="\t", index_col=0)["Mean"]
    subj = pd.read_csv(subj_path)
    idc = [c for c in ("participant_id", "subject") if c in subj.columns][0]
    out = {}
    for pid, j in zip(subj[idc], subj["stan_idx"]):
        for m in (1, 2):
            if task == "risk":
                out[(pid, m)] = tuple(float(summ[f"{nm}[{m},{j}]"]) for nm in ("b1", "q0", "a_conf", "a_disc"))
            elif task == "pit":
                out[(pid, m)] = tuple(float(summ[f"{nm}[{m},{j}]"]) for nm in ("b1", "b3", "b4", "a1"))
            else:
                out[(pid, m)] = tuple(float(summ[f"{nm}[{j},{m}]"]) for nm in ("alpha1", "forget", "beta1m", "beta1t", "beta2", "betac"))
    return out, summ_path.name


def rmse(x):
    return float(np.sqrt(np.mean(np.square(x))))


def style():
    sns.set_theme(style="ticks", context="notebook", font_scale=1.2, rc={"font.family": "Arial"})


def finish(fig, stem: str, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / f"{stem}.png", dpi=320, bbox_inches="tight")
    fig.savefig(out_dir / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("Saved", out_dir / f"{stem}.png")


def curve_and_scatter(ppc: pd.DataFrame, cond: str, order, palette, labels, ylabel: str, xlabel: str, stem: str, out_dir: Path,
                      panel_a_title: str, legend_title: str | None, xticks, task: str, summary: list):
    """Shared layout of S4 and S5: (A) group learning curves, observed vs model; (B) participant-level scatter."""
    sessions = [1, 2]
    fig = plt.figure(figsize=(7.2, 7.0))
    gs = fig.add_gridspec(2, 2, left=0.09, right=0.98, top=0.84, bottom=0.08, hspace=0.78, wspace=0.22)
    for i, sess in enumerate(sessions):
        ax = plt.subplot(gs[0, i])
        dd = ppc[ppc["session"] == sess]
        sub = dd.groupby(["subject", cond, "exposure"], as_index=False).agg(choice=("choice", "mean"), pred=("pred", "mean"))
        grp = sub.groupby([cond, "exposure"], as_index=False).agg(choice=("choice", "mean"), pred=("pred", "mean"), n=("subject", "nunique"))
        grp = grp[grp["n"] >= MIN_SUBJECTS]
        for c in order:
            g = grp[grp[cond] == c].sort_values("exposure")
            ax.plot(g["exposure"], g["choice"], color=palette[c], linewidth=3)
            ax.plot(g["exposure"], g["pred"], color="0.1", linewidth=2, linestyle=(0, (1, 1)))
        ax.axhline(0.5, color="k", alpha=0.08, zorder=-1)
        ax.set(xlim=(0.7, max(xticks) + 0.3), xticks=xticks)
        ax.set_xticklabels(xticks, fontsize=9, color=GREY)
        ax.set_xlabel(xlabel, fontsize=9, color=GREY, labelpad=1)
        ax.set_ylabel(ylabel if i == 0 else "", fontsize=11, color=GREY)
        if i:
            ax.set_yticklabels([])
        ax.set_title(f"Session {sess}", loc="left", fontsize=11, color=GREY)
        if i == 0:
            for c in order:
                ax.plot([], [], color=palette[c], lw=4, label=labels[c])
            ax.plot([], [], color="0.1", linestyle=(0, (1, 1)), lw=2.2, label="MODEL")
            ax.legend(loc="upper left", bbox_to_anchor=(0, 1.33), ncol=len(order) + 1, frameon=False, fontsize=9, borderpad=0,
                      borderaxespad=0, handletextpad=0.45, title=legend_title, title_fontsize=9)
            ax.annotate(panel_a_title, (0, 0), (-0.13, 1.43), "axes fraction", ha="left", va="bottom", color="#505050", fontsize=14)
        sns.despine(ax=ax)
    for i, sess in enumerate(sessions):
        ax = plt.subplot(gs[1, i])
        dd = ppc[ppc["session"] == sess]
        gb = dd.groupby(["subject", cond], as_index=False).agg(choice=("choice", "mean"), pred=("pred", "mean"))
        rho = float(stats.spearmanr(gb["choice"], gb["pred"]).statistic)
        e = rmse(gb["choice"] - gb["pred"])
        summary.append(dict(task=task, panel="B participant x condition", session=sess, n_points=len(gb), n_participants=gb["subject"].nunique(),
                            spearman_rho=rho, rmse=e))
        sns.scatterplot(x="choice", y="pred", hue=cond, hue_order=order, data=gb, palette=palette, legend=False, ax=ax, s=36, alpha=0.8)
        ax.plot([-1, 2], [-1, 2], color="k", alpha=0.35, zorder=-1)
        ax.annotate(f"RMSE = {e:0.3f}\n$\\rho$ = {rho:0.3f}", (0, 0), (0.01, 0.98), "axes fraction", ha="left", va="top", color="#505050", fontsize=10)
        ax.set(xlim=(-0.02, 1.02), ylim=(-0.02, 1.02), xticks=np.linspace(0, 1, 6), yticks=np.linspace(0, 1, 6))
        ax.set_xticklabels([f"{v:.1f}" for v in np.linspace(0, 1, 6)], fontsize=9, color=GREY)
        ax.set_xlabel("Observed", fontsize=9, color=GREY)
        ax.set_ylabel("Predicted" if i == 0 else "", fontsize=11, color=GREY)
        if i:
            ax.set_yticklabels([])
        else:
            ax.annotate("B. Observed & model-predicted choice behavior", (0, 0), (-0.13, 1.20), "axes fraction", ha="left", va="bottom", color="#505050", fontsize=14)
        ax.set_title(f"Session {sess}", loc="left", fontsize=11, color=GREY)
        sns.despine(ax=ax)
    finish(fig, stem, out_dir)


# --------------------------------------------------------------------------------------------------------------- S4
def ppc_risk(repo: Path, out_dir: Path, summary: list):
    data, _ = td.load_risk(repo)
    pars, fit = participant_means("risk", repo)
    rows = []
    for (pid, m), g in data.groupby(["subject", "session"], sort=False):
        if (pid, m) not in pars:
            continue
        p, y = tm.risk_run(g["K"].to_numpy(), g["R"].to_numpy(), pars[(pid, m)], Y=g["Y"].to_numpy())
        rows.append(pd.DataFrame(dict(subject=pid, session=m, exposure=g["exposure"].to_numpy(), cond=g["probability"].to_numpy(),
                                      choice=y.astype(float), pred=p)))
    ppc = pd.concat(rows, ignore_index=True).rename(columns={"cond": "probability"})
    order = [0.2, 0.5, 0.8]
    palette = {0.2: "#66c2a5", 0.5: "#fc8d62", 0.8: "#8da0cb"}
    labels = {0.2: "0.2", 0.5: "0.5", 0.8: "0.8"}
    print(f"RISK: {ppc.subject.nunique()} participants, joint fit {fit}")
    curve_and_scatter(ppc, "probability", order, palette, labels, "p(Risky)", "Exposure", "figS4_risk_ppc", out_dir,
                      "A. Observed & model-predicted learning curves", "p(Reward)", [1, 3, 5, 7, 9, 11, 13, 15], "risk", summary)


# --------------------------------------------------------------------------------------------------------------- S5
def ppc_pit(repo: Path, out_dir: Path, summary: list):
    data, _ = td.load_pit(repo)
    pars, fit = participant_means("pit", repo)
    rows = []
    for (pid, m), g in data.groupby(["subject", "session"], sort=False):
        if (pid, m) not in pars:
            continue
        p, y, _ = tm.pit_run(g["K"].to_numpy(), g["V"].to_numpy(), pars[(pid, m)], R=g["R"].to_numpy(), Y=g["Y"].to_numpy())
        typ = np.where(g["V"].to_numpy() == 1, np.where(g["action"].to_numpy() == "go", "GW", "NGW"),
                       np.where(g["action"].to_numpy() == "go", "GAL", "NGAL"))
        rows.append(pd.DataFrame(dict(subject=pid, session=m, exposure=g["exposure"].to_numpy(), trial_type=typ, choice=y.astype(float), pred=p)))
    ppc = pd.concat(rows, ignore_index=True)
    order = ["GW", "NGW", "GAL", "NGAL"]
    palette = dict(zip(order, ["#234f81", "#8e9cb8", "#bf8a82", "#812623"]))
    print(f"PIT: {ppc.subject.nunique()} participants, joint fit {fit}")
    curve_and_scatter(ppc, "trial_type", order, palette, {k: k for k in order}, "p(Go)", "Trial", "figS5_pit_ppc", out_dir,
                      "A. Observed & model-predicted learning curves", None, [1, 3, 5, 7, 9, 11, 13, 15], "pit", summary)


# --------------------------------------------------------------------------------------------------------------- S6
def ppc_twostep(repo: Path, out_dir: Path, summary: list):
    data, _ = td.load_twostep(repo)
    pars, fit = participant_means("twostep", repo)
    rows = []
    for (pid, m), g in data.groupby(["participant_id", "session"], sort=False):
        if (pid, m) not in pars:
            continue
        g = g.sort_values("_row")
        o = tm.twostep_run(pars[(pid, m)], c1=g["c1"].to_numpy(), c2=g["c2"].to_numpy(), st=g["st"].to_numpy(), r=g["r"].to_numpy())
        c1, p1 = o["c1"], o["p1"]
        stay_obs = (c1[1:] == c1[:-1]).astype(float)
        stay_pred = np.where(c1[:-1] == 1, p1[1:], 1 - p1[1:])
        rows.append(pd.DataFrame(dict(subject=pid, session=m, prior_reward=g["r"].to_numpy()[:-1], prior_common=g["transition_bin"].to_numpy()[:-1],
                                      stay=stay_obs, pred=stay_pred)))
    d = pd.concat(rows, ignore_index=True)
    print(f"two-step: {d.subject.nunique()} participants, {len(d)} trial pairs, joint fit {fit}")
    sub = d.groupby(["subject", "session", "prior_reward", "prior_common"], as_index=False).agg(stay=("stay", "mean"), pred=("pred", "mean"))
    style()
    fig = plt.figure(figsize=(7.4, 6.6))
    gs = fig.add_gridspec(2, 2, left=0.09, right=0.98, top=0.86, bottom=0.08, hspace=0.62, wspace=0.22)
    cols = {1: "#3182bd", 0: "#de2d26"}   # common, rare
    for i, sess in enumerate([1, 2]):
        ax = plt.subplot(gs[0, i])
        s = sub[sub["session"] == sess]
        xs, w = np.arange(2), 0.17
        for k, (tr, nm) in enumerate(((1, "common"), (0, "rare"))):
            for j, (kind, off) in enumerate((("stay", -w / 2 - 0.0), ("pred", w / 2))):
                means, sems = [], []
                for rw in (1, 0):
                    v = s[(s["prior_reward"] == rw) & (s["prior_common"] == tr)][kind]
                    means.append(v.mean())
                    sems.append(v.std(ddof=1) / np.sqrt(len(v)))
                x = xs + (k - 0.5) * 2 * w + (-w / 2 if kind == "stay" else w / 2) * 0.98
                ax.bar(x, means, width=w * 0.95, color=cols[tr] if kind == "stay" else "white", edgecolor=cols[tr], linewidth=1.6,
                       hatch="" if kind == "stay" else "///", yerr=sems if kind == "stay" else None, capsize=2, error_kw=dict(lw=1))
        ax.set_xticks(xs)
        ax.set_xticklabels(["Reward", "No reward"], fontsize=9, color=GREY)
        ax.set_ylim(0.45, 1.0)
        ax.set_ylabel("p(Stay)" if i == 0 else "", fontsize=11, color=GREY)
        if i:
            ax.set_yticklabels([])
        ax.set_title(f"Session {sess}", loc="left", fontsize=11, color=GREY)
        if i == 0:
            handles = [Patch(facecolor=cols[1], edgecolor=cols[1], label="common transition (observed)"),
                       Patch(facecolor=cols[0], edgecolor=cols[0], label="rare transition (observed)"),
                       Patch(facecolor="white", edgecolor="0.3", hatch="///", label="model")]
            ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0, 1.32), ncol=3, frameon=False, fontsize=8.5, borderpad=0,
                      borderaxespad=0, handletextpad=0.5, columnspacing=1.2)
            ax.annotate("A. Observed & model-predicted stays", (0, 0), (-0.13, 1.45), "axes fraction", ha="left", va="bottom", color="#505050", fontsize=14)
        sns.despine(ax=ax)
        # numbers for the record
        for rw in (1, 0):
            for tr in (1, 0):
                v = s[(s["prior_reward"] == rw) & (s["prior_common"] == tr)]
                summary.append(dict(task="twostep", panel=f"A prior reward={rw} common={tr}", session=sess, n_points=len(v), n_participants=len(v),
                                    observed_mean=float(v["stay"].mean()), predicted_mean=float(v["pred"].mean())))
    by_tr = d.groupby(["subject", "session", "prior_common"], as_index=False).agg(stay=("stay", "mean"), pred=("pred", "mean"))
    for i, sess in enumerate([1, 2]):
        ax = plt.subplot(gs[1, i])
        gb = by_tr[by_tr["session"] == sess]
        rho_all = float(stats.spearmanr(gb["stay"], gb["pred"]).statistic)
        for tr, nm in ((1, "common"), (0, "rare")):
            g = gb[gb["prior_common"] == tr]
            rho = float(stats.spearmanr(g["stay"], g["pred"]).statistic)
            summary.append(dict(task="twostep", panel=f"B participant stays, prior {nm}", session=sess, n_points=len(g), n_participants=g["subject"].nunique(),
                                spearman_rho=rho, rmse=rmse(g["stay"] - g["pred"])))
            ax.scatter(g["stay"], g["pred"], s=34, alpha=0.8, color=cols[tr], label=f"prior {nm}: $\\rho$ = {rho:0.2f}")
        ax.plot([0, 1], [0, 1], color="k", alpha=0.35, zorder=-1)
        ax.set(xlim=(0.2, 1.02), ylim=(0.2, 1.02))
        ax.set_xlabel("Observed", fontsize=9, color=GREY)
        ax.set_ylabel("Predicted" if i == 0 else "", fontsize=11, color=GREY)
        if i:
            ax.set_yticklabels([])
        else:
            ax.annotate("B. Participant-level stay probabilities", (0, 0), (-0.13, 1.18), "axes fraction", ha="left", va="bottom", color="#505050", fontsize=14)
        ax.legend(loc="lower right", frameon=False, fontsize=8)
        ax.set_title(f"Session {sess}", loc="left", fontsize=11, color=GREY)
        sns.despine(ax=ax)
    finish(fig, "figS6_twostep_ppc", out_dir)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", default="all", choices=["all", "risk", "pit", "twostep"])
    ap.add_argument("--repo-root", default=str(REPO))
    args = ap.parse_args()
    repo = Path(args.repo_root)
    out_dir = repo / "outputs" / "figures"
    style()
    summary: list = []
    tasks = ["risk", "pit", "twostep"] if args.task == "all" else [args.task]
    for t in tasks:
        {"risk": ppc_risk, "pit": ppc_pit, "twostep": ppc_twostep}[t](repo, out_dir, summary)
    res = pd.DataFrame(summary)
    res_dir = HERE / "results"
    res_dir.mkdir(exist_ok=True)
    path = res_dir / ("ppc_summary.csv" if args.task == "all" else f"ppc_summary_{args.task}.csv")
    res.round(4).to_csv(path, index=False)
    print(res.round(3).to_string(index=False))
    print("Wrote", path)


if __name__ == "__main__":
    main()
