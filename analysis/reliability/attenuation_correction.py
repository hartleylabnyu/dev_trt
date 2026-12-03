#!/usr/bin/env python3
"""Attenuation-corrected cross-session correlation (Bayesian errors-in-variables model).

Following Katahira et al. (2024): each session is fitted independently (no parameter is
shared across sessions); the participant-level posterior mean and posterior SD of a
parameter are treated as a noisy measurement of the participant's latent session-specific
value; the latent values follow a bivariate Gaussian across sessions, and the model
estimates its correlation rho while accounting for each participant's measurement
uncertainty.

  plain model       models/stan/reliability/session_correlation_attenuation_nc.stan
  age-moderated     models/stan/reliability/session_correlation_attenuation_age_nc.stan
                    (rho depends on standardized age on Fisher's z scale, Wang & Daniels 2013;
                    each session's latent mean has its own age slope)

Inputs: the single-session fits written by analysis/stan_fitting/fit_models.py (--session 1/2)
and, for the age model, data/analysis_ready/age_session1_<task>.csv (age of every analysed
participant, written by analysis/data_prep/trial_data.py).

Outputs (data/parameter_estimates/<task>/):
    <task>_attenuation_correction_summary.csv        rho posterior median and 95% CrI
    <task>_attenuation_correction_age_summary.csv    age effect on rho (--age)

Usage:
    python analysis/reliability/attenuation_correction.py --task risk --tag samp10k
    python analysis/reliability/attenuation_correction.py --task risk --tag samp10k --age
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from cmdstanpy import CmdStanModel

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "analysis" / "stan_fitting"))
from fit_models import MODELS  # noqa: E402

PARAMS = {
    "risk": [("b1", "beta"), ("q0", "Q0"), ("a_conf", "eta_confirm"), ("a_disc", "eta_disconfirm")],
    "pit": [("b1", "beta"), ("b3", "tau_gain"), ("b4", "tau_loss"), ("a1", "eta")],
    "twostep": [("beta1m", "beta_MB"), ("beta1t", "beta_MF"), ("alpha1", "eta"), ("forget", "phi"),
                ("betac", "beta_c"), ("beta2", "beta_2")],
}
STAN = {
    "plain": REPO / "models" / "stan" / "reliability" / "session_correlation_attenuation_nc.stan",
    "age": REPO / "models" / "stan" / "reliability" / "session_correlation_attenuation_age_nc.stan",
}
PRIORS = dict(prec_mu_theta=0.001, prec_mu_beta=0.001, b_sigma_theta=100.0, b_sigma_beta=100.0)


def latest(directory: Path, pattern: str) -> Path:
    hits = sorted(directory.glob(pattern))
    if not hits:
        raise FileNotFoundError(f"No file matching {pattern} in {directory}")
    return hits[-1]


def read_session(task: str, session: int, tag: str, directory: Path) -> pd.DataFrame:
    stem = MODELS[task]["stem_single"] + f"_indep_s{session}" + (f"_{tag}" if tag else "")
    summ = pd.read_csv(latest(directory, f"{stem}_summary_*.tsv"), sep="\t")
    subj = pd.read_csv(latest(directory, f"{stem}_subjects_*.csv"))
    summ = summ.rename(columns={summ.columns[0]: "variable"})
    frames = []
    for name, _ in PARAMS[task]:
        d = summ[summ["variable"].str.fullmatch(rf"{name}\[\d+\]", na=False)][["variable", "Mean", "StdDev"]].copy()
        d["stan_idx"] = d["variable"].str.extract(r"\[(\d+)\]").astype(int)
        d = d.merge(subj, on="stan_idx", validate="one_to_one")
        d["parameter"] = name
        frames.append(d.rename(columns={"Mean": "estimate", "StdDev": "se"})[["participant_id", "parameter", "estimate", "se"]])
    out = pd.concat(frames, ignore_index=True)
    if not np.isfinite(out[["estimate", "se"]]).all().all() or (out["se"] <= 0).any():
        raise ValueError(f"Invalid estimate or posterior SD in session {session} fit")
    return out


def q3(x: np.ndarray):
    return [float(v) for v in np.quantile(x, [0.5, 0.025, 0.975])]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", required=True, choices=list(PARAMS))
    ap.add_argument("--tag", default="", help="Tag used when the single-session fits were run (fit_models.py --tag).")
    ap.add_argument("--age", action="store_true", help="Fit the age-moderated model instead of the plain model.")
    ap.add_argument("--repo-root", default=str(REPO))
    ap.add_argument("--in-dir", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--chains", type=int, default=4)
    ap.add_argument("--iter-warmup", type=int, default=2000)
    ap.add_argument("--iter-sampling", type=int, default=5000)
    ap.add_argument("--adapt-delta", type=float, default=0.99)
    ap.add_argument("--seed", type=int, default=20261002)
    args = ap.parse_args()

    repo = Path(args.repo_root).resolve()
    directory = Path(args.in_dir) if args.in_dir else repo / "data" / "parameter_estimates" / args.task
    out_dir = Path(args.out_dir) if args.out_dir else directory
    out_dir.mkdir(parents=True, exist_ok=True)

    s1 = read_session(args.task, 1, args.tag, directory)
    s2 = read_session(args.task, 2, args.tag, directory)
    ages = None
    if args.age:
        ages = pd.read_csv(repo / "data" / "analysis_ready" / f"age_session1_{args.task}.csv").rename(
            columns={"participant": "participant_id"})
        ages["age_z"] = (ages["age"] - ages["age"].mean()) / ages["age"].std(ddof=1)

    model = CmdStanModel(stan_file=str(STAN["age" if args.age else "plain"]))
    rows = []
    for i, (name, label) in enumerate(PARAMS[args.task]):
        a = s1[s1.parameter == name].drop(columns="parameter")
        b = s2[s2.parameter == name].drop(columns="parameter")
        d = a.merge(b, on="participant_id", suffixes=("_s1", "_s2"), validate="one_to_one")
        if ages is not None:
            d = d.merge(ages[["participant_id", "age_z"]], on="participant_id", validate="one_to_one")
        d = d.sort_values("participant_id").reset_index(drop=True)
        data = dict(N=len(d), theta1_hat=d.estimate_s1.tolist(), se1=d.se_s1.tolist(),
                    theta2_hat=d.estimate_s2.tolist(), se2=d.se_s2.tolist(), **PRIORS)
        if ages is not None:
            data["age_z"] = d.age_z.tolist()
        print(f"[{args.task}] {name} ({i + 1}/{len(PARAMS[args.task])}) n={len(d)}", flush=True)
        fit = model.sample(data=data, chains=args.chains, parallel_chains=min(args.chains, 4),
                           iter_warmup=args.iter_warmup, iter_sampling=args.iter_sampling,
                           seed=args.seed + i, adapt_delta=args.adapt_delta, max_treedepth=15, show_progress=False)
        summ = fit.summary(sig_figs=6)
        mv = fit.method_variables()
        n_div = int(np.asarray(mv["divergent__"]).sum())
        n_td = int((np.asarray(mv["treedepth__"]) >= 15).sum())
        max_rhat = float(pd.to_numeric(summ["R_hat"], errors="coerce").max())
        if not args.age:
            rho = fit.stan_variable("rho").reshape(-1)
            med, lo, hi = q3(rho)
            r = summ.loc["rho"]
            flagged = bool(r["R_hat"] > 1.01 or r["ESS_bulk"] < 400 or r["ESS_tail"] < 400 or n_div > 0 or n_td > 0)
            rows.append(dict(task=args.task, param=name, label=label, n=len(d), flagged=flagged,
                             rho_median=med, rho_lo=lo, rho_hi=hi, rho_rhat=float(r["R_hat"]),
                             rho_ess_bulk=float(r["ESS_bulk"]), rho_ess_tail=float(r["ESS_tail"]),
                             max_rhat=max_rhat, n_divergent=n_div, n_treedepth_hits=n_td,
                             n_total_draws=int(len(rho))))
            print(f"   rho = {med:.3f} [{lo:.3f}, {hi:.3f}]  Rhat={r['R_hat']:.4f}  div={n_div}", flush=True)
        else:
            b = fit.stan_variable("beta_rho_age").reshape(-1)
            bm = fit.stan_variable("beta_mean_age")
            med, lo, hi = q3(b)
            r = summ.loc["beta_rho_age"]
            flagged = bool(r["R_hat"] > 1.01 or r["ESS_bulk"] < 400 or n_div > 0 or n_td > 0)
            m1, m1lo, m1hi = q3(bm[:, 0])
            m2, m2lo, m2hi = q3(bm[:, 1])
            rows.append(dict(task=args.task, param=name, label=label, n=len(d), flagged=flagged,
                             beta_rho_age_median=med, beta_rho_age_lo=lo, beta_rho_age_hi=hi,
                             beta_mean_age_s1_median=m1, beta_mean_age_s1_lo=m1lo, beta_mean_age_s1_hi=m1hi,
                             beta_mean_age_s2_median=m2, beta_mean_age_s2_lo=m2lo, beta_mean_age_s2_hi=m2hi,
                             beta_rho_age_rhat=float(r["R_hat"]), beta_rho_age_ess_bulk=float(r["ESS_bulk"]),
                             max_rhat=max_rhat, n_divergent=n_div, n_treedepth_hits=n_td))
            print(f"   beta_age = {med:.3f} [{lo:.3f}, {hi:.3f}]  Rhat={r['R_hat']:.4f}  div={n_div}", flush=True)

    out = pd.DataFrame(rows)
    path = out_dir / (f"{args.task}_attenuation_correction_age_summary.csv" if args.age
                      else f"{args.task}_attenuation_correction_summary.csv")
    out.to_csv(path, index=False)
    meta = dict(task=args.task, age_model=args.age, tag=args.tag, n_per_parameter=int(out["n"].iloc[0]),
                chains=args.chains, iter_warmup=args.iter_warmup, iter_sampling=args.iter_sampling,
                adapt_delta=args.adapt_delta, max_treedepth=15, priors=PRIORS,
                stan_file=STAN["age" if args.age else "plain"].name,
                all_diagnostics_passed=bool(~out["flagged"].any()))
    Path(str(path).replace(".csv", "_metadata.json")).write_text(json.dumps(meta, indent=2) + "\n")
    print(f"Wrote {path}")
    if out["flagged"].any():
        print("WARNING: some fits failed the diagnostic checks:\n", out.loc[out.flagged, ["param", "rho_rhat" if not args.age else "beta_rho_age_rhat"]])


if __name__ == "__main__":
    main()
