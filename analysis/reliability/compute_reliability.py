#!/usr/bin/env python3
"""Test-retest reliability of model parameters from a joint (both-session) hierarchical fit.

For every parameter of one task:
  * Spearman's rho between participants' session-1 and session-2 posterior means
  * model-derived ICC(C,1) of the same posterior means: the two-way consistency ICC for two sessions,
        ICC(C,1) = (MSR - MSE) / (MSR + MSE) = 2 Cov(x1, x2) / (Var(x1) + Var(x2))     (McGraw & Wong, 1996)
    It equals the Pearson correlation when the two sessions' variances are equal and is otherwise slightly lower;
    the Pearson r is reported as well.
  * 95% confidence intervals for rho and ICC(C,1): percentile participant bootstrap (10,000 resamples). The random
    streams are numpy default_rng seeds fixed per parameter (rho: 20260921 + k, ICC: 20261921 + k, k = position of
    the parameter in PARAMETERS), which makes every interval exactly reproducible.
  * age moderation of the cross-session relationship: the session-1 x standardized-age interaction in
        session_2 ~ session_1 * z_age
    once on the raw posterior means (relevant to ICC / Pearson) and once on ranks (relevant to Spearman's rho).

Age is the age recorded in the participant's session-1 run (data/analysis_ready/age_session1_<task>.csv, written by
analysis/data_prep/trial_data.py), available for every analysed participant.

Usage (from the repository root):
    python analysis/reliability/compute_reliability.py --task risk \
        --summary data/parameter_estimates/risk/<joint summary>.tsv \
        --subjects data/parameter_estimates/risk/<joint subjects>.csv [--out ...] [--boot 10000]
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

REPO = Path(__file__).resolve().parents[2]

# parameter -> (Stan variable, label); the order fixes the bootstrap seeds
SPEC = {
    "risk": dict(
        bracket="session_first",
        params={"b1": ("b1", "beta"), "q0": ("q0", "Q0"), "a_conf": ("a_conf", "eta_confirm"), "a_disc": ("a_disc", "eta_disconfirm")},
    ),
    "pit": dict(
        bracket="session_first",
        params={"b1": ("b1", "beta"), "b3": ("b3", "tau_gain"), "b4": ("b4", "tau_loss"), "a1": ("a1", "eta")},
    ),
    "twostep": dict(
        bracket="subject_first",
        params={
            "alpha1": ("alpha1_sess", "eta"),
            "forget": ("forget_sess", "phi"),
            "beta1m": ("beta1m_sess", "beta_MB"),
            "beta1t": ("beta1t_sess", "beta_MF"),
            "beta2": ("beta2_sess", "beta_2"),
            "betac": ("betac_sess", "beta_c"),
        },
    ),
}


def icc_c1(x: np.ndarray, y: np.ndarray) -> float:
    return float(2 * np.cov(x, y)[0, 1] / (np.var(x, ddof=1) + np.var(y, ddof=1)))


def bootstrap(x: np.ndarray, y: np.ndarray, fn, n_boot: int, seed: int) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n = len(x)
    vals = np.empty(n_boot)
    for b in range(n_boot):
        i = rng.integers(0, n, size=n)
        vals[b] = fn(x[i], y[i])
    vals = vals[np.isfinite(vals)]
    lo, hi = np.quantile(vals, [0.025, 0.975])
    return float(lo), float(hi)


def age_interaction(x: np.ndarray, y: np.ndarray, age: np.ndarray, rank: bool) -> tuple[int, float, float]:
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(age)
    x, y, age = x[ok], y[ok], age[ok]
    if len(x) < 10:
        return len(x), np.nan, np.nan
    z = (age - age.mean()) / age.std(ddof=1)
    if rank:
        x, y = stats.rankdata(x), stats.rankdata(y)
    design = np.column_stack([np.ones(len(x)), x, z, x * z])
    coef, *_ = np.linalg.lstsq(design, y, rcond=None)
    resid = y - design @ coef
    dof = len(y) - design.shape[1]
    cov = (resid @ resid / dof) * np.linalg.inv(design.T @ design)
    t = float(coef[3] / np.sqrt(cov[3, 3]))
    return len(x), t, float(2 * stats.t.sf(abs(t), dof))


def session_means(summary: pd.DataFrame, subjects: pd.DataFrame, stan_name: str, bracket: str) -> pd.DataFrame:
    col = summary.columns[0]
    pat = re.compile(rf"^{re.escape(stan_name)}\[(\d+),(\d+)\]$")
    ex = summary[col].astype(str).str.extract(pat)
    d = summary.loc[ex.notna().all(axis=1), [col, "Mean"]].copy()
    a, b = ex.loc[d.index, 0].astype(int), ex.loc[d.index, 1].astype(int)
    d["stan_idx"] = (b if bracket == "session_first" else a).to_numpy()
    d["session"] = (a if bracket == "session_first" else b).to_numpy()
    w = d.pivot(index="stan_idx", columns="session", values="Mean").rename(columns={1: "s1", 2: "s2"}).reset_index()
    return w.merge(subjects, on="stan_idx", how="left")


def fmt(x: float) -> str:
    return f"{x:.2f}".replace("0.", ".", 1).replace("-.", "−.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", required=True, choices=list(SPEC))
    ap.add_argument("--summary", required=True)
    ap.add_argument("--subjects", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--boot", type=int, default=10000)
    ap.add_argument("--repo-root", default=str(REPO))
    args = ap.parse_args()
    repo = Path(args.repo_root)
    spec = SPEC[args.task]
    out = Path(args.out) if args.out else repo / "data" / "parameter_estimates" / args.task / f"{args.task}_reliability.csv"

    summary = pd.read_csv(args.summary, sep="\t")
    subj = pd.read_csv(args.subjects)
    idc = [c for c in ("subject", "participant_id") if c in subj.columns][0]
    subj = subj.rename(columns={idc: "participant"})[["stan_idx", "participant"]]
    age = pd.read_csv(repo / "data" / "analysis_ready" / f"age_session1_{args.task}.csv")

    rows = []
    for k, (p, (stan_name, label)) in enumerate(spec["params"].items()):
        d = session_means(summary, subj, stan_name, spec["bracket"]).dropna(subset=["s1", "s2"]).merge(age, on="participant", how="left")
        x, y = d["s1"].to_numpy(float), d["s2"].to_numpy(float)
        rho, rho_p = stats.spearmanr(x, y)
        rlo, rhi = bootstrap(x, y, lambda a, b: stats.spearmanr(a, b).statistic, args.boot, 20260921 + k)
        icc = icc_c1(x, y)
        ilo, ihi = bootstrap(x, y, icc_c1, args.boot, 20261921 + k)
        a = d["age"].to_numpy(float)
        n_age, t_rank, p_rank = age_interaction(x, y, a, rank=True)
        _, t_raw, p_raw = age_interaction(x, y, a, rank=False)
        rows.append(dict(parameter=p, label=label, n=len(d), spearman_rho=rho, spearman_ci_lo=rlo, spearman_ci_hi=rhi, spearman_p=rho_p,
                         icc_c1=icc, icc_ci_lo=ilo, icc_ci_hi=ihi, pearson_r=float(np.corrcoef(x, y)[0, 1]),
                         age_n=n_age, age_p_rank=p_rank, age_t_rank=t_rank, age_p_raw=p_raw, age_t_raw=t_raw))
    res = pd.DataFrame(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(out, index=False)

    print(f"\n== {args.task}: {int(res['n'].max())} participants, bootstrap B = {args.boot} ==")
    print("Spearman:  ", "; ".join(f"{r.label} (rho = {fmt(r.spearman_rho)}, [{fmt(r.spearman_ci_lo)}, {fmt(r.spearman_ci_hi)}])" for r in res.itertuples()))
    print("ICC(C,1):  ", "; ".join(f"{r.label} = {fmt(r.icc_c1)} [{fmt(r.icc_ci_lo)}, {fmt(r.icc_ci_hi)}]" for r in res.itertuples()))
    print("Age (rank):", "; ".join(f"{r.label}, p = {fmt(r.age_p_rank)}" for r in res.itertuples()), f"  [n = {int(res['age_n'].iloc[0])}]")
    print("Age (raw): ", "; ".join(f"{r.label}, p = {fmt(r.age_p_raw)}" for r in res.itertuples()))
    print("Wrote", out)


if __name__ == "__main__":
    main()
