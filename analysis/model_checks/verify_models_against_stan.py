#!/usr/bin/env python3
"""Check that the Python models of task_models.py are the Stan models.

For a posterior sample written by analysis/stan_fitting/fit_models.py the script recomputes, from the parameters of a
few draws, the log posterior with the Python replay functions (likelihood of every observed choice plus the priors and
the log-Jacobian of the constrained parameters) and compares it with the ``lp__`` of CmdStan. CmdStan drops terms that
are constant in the parameters, so the check is that (Python log posterior - lp__) is the same constant in every draw
(to within 0.01: the stored draws have 6-7 significant digits, a log posterior of -35,000 is only reproduced to about 1e-3;
a wrong model would differ by whole units).

    python analysis/model_checks/verify_models_against_stan.py --task risk --posterior-sample <file>.tsv.gz [--session 1]
    python analysis/model_checks/verify_models_against_stan.py --task twostep --smoke-fit 20   # refit 20 participants first (about 3 min)

(``--max-subjects`` / ``--subject-seed`` must be those of the fit; for the shipped full fits leave them out.)
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import expit

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "analysis" / "stan_fitting"))
import fit_models as fm  # noqa: E402
import task_models as tm  # noqa: E402


def bern_ll(p, y):
    p = np.clip(p, 1e-300, 1 - 1e-16)
    return float(np.sum(np.where(y == 1, np.log(p), np.log1p(-p))))


def std_normal_lp(x):
    x = np.asarray(x, float)
    return float(np.sum(-0.5 * x**2 - 0.5 * np.log(2 * np.pi)))


def normal_lp(x, mu, sd):
    x = np.asarray(x, float)
    return float(np.sum(-0.5 * ((x - mu) / sd) ** 2 - np.log(sd) - 0.5 * np.log(2 * np.pi)))


def col(row, name, *idx):
    return float(row[f"{name}[{','.join(str(i) for i in idx)}]"]) if idx else float(row[name])


def log_posterior(task: str, joint: bool, data: pd.DataFrame, nj: int, row: pd.Series) -> float:
    """Likelihood + priors + log-Jacobian (all of Stan's terms up to the constants it drops)."""
    ll = 0.0
    idc = "J"
    if task == "risk":
        for (j, m), g in data.groupby(["J", "session"], sort=False):
            pars = [col(row, nm, m, j) if joint else col(row, nm, j) for nm in ("b1", "q0", "a_conf", "a_disc")]
            p, _ = tm.risk_run(g["K"].to_numpy(), g["R"].to_numpy(), pars, Y=g["Y"].to_numpy())
            ll += bern_ll(p, g["Y"].to_numpy())
        if joint:
            th = [col(row, "theta_mu", i, m) for i in range(1, 5) for m in (1, 2)]
            lp = normal_lp(th, 0, 2)
            lp += std_normal_lp([col(row, "theta_c_pr", i, j) for i in range(1, 5) for j in range(1, nj + 1)])
            lp += std_normal_lp([col(row, "theta_d_pr", i, j) for i in range(1, 5) for j in range(1, nj + 1)])
            sig = np.array([col(row, "sigma", i, m) for i in range(1, 5) for m in (1, 2)])
        else:
            lp = normal_lp([col(row, "theta_mu", i) for i in range(1, 5)], 0, 2)
            lp += std_normal_lp([col(row, "theta_pr", i, j) for i in range(1, 5) for j in range(1, nj + 1)])
            sig = np.array([col(row, "sigma", i) for i in range(1, 5)])
        lp += float(stats.t.logpdf(sig, df=3).sum()) + float(np.log(sig).sum())
        return ll + lp
    if task == "pit":
        for (j, m), g in data.groupby(["J", "session"], sort=False):
            pars = [col(row, nm, m, j) if joint else col(row, nm, j) for nm in ("b1", "b3", "b4", "a1")]
            p, _, _ = tm.pit_run(g["K"].to_numpy(), g["V"].to_numpy(), (pars[0], pars[1], pars[2], pars[3]),
                                 R=g["R"].to_numpy(), Y=g["Y"].to_numpy())
            ll += bern_ll(p, g["Y"].to_numpy())
        if joint:
            lp = std_normal_lp([col(row, "theta_mu", i, m) for i in range(1, 5) for m in (1, 2)])
            lp += std_normal_lp([col(row, "theta_c_pr", i, j) for i in range(1, 5) for j in range(1, nj + 1)])
            lp += std_normal_lp([col(row, "theta_d_pr", i, j) for i in range(1, 5) for j in range(1, nj + 1)])
            sig = np.array([col(row, "sigma", i, m) for i in range(1, 5) for m in (1, 2)])
        else:
            lp = std_normal_lp([col(row, "theta_mu", i) for i in range(1, 5)])
            lp += std_normal_lp([col(row, "theta_pr", i, j) for i in range(1, 5) for j in range(1, nj + 1)])
            sig = np.array([col(row, "sigma", i) for i in range(1, 5)])
        lp += float(stats.t.logpdf(sig, df=3).sum()) + float(np.log(sig).sum())
        return ll + lp
    # two-step (joint): priors are `~` statements, so only the parameter-dependent terms are kept; constants cancel in the comparison
    names = ("alpha1", "forget", "beta1m", "beta1t", "beta2", "betac")
    for (j, m), g in data.groupby(["J", "session"], sort=False):
        pars = tuple(col(row, nm, j, m) for nm in names)
        o = tm.twostep_run(pars, c1=g["c1"].to_numpy(), c2=g["c2"].to_numpy(), st=g["st"].to_numpy(), r=g["r"].to_numpy())
        ll += bern_ll(o["p1"], g["c1"].to_numpy()) + bern_ll(o["p2"], g["c2"].to_numpy())
    q = lambda x: -0.5 * float(np.sum(np.asarray(x, float) ** 2))
    lp = q([col(row, "alpha1_mu", m) / 1.5 for m in (1, 2)]) + q([col(row, "forget_mu", m) / 1.5 for m in (1, 2)])
    lp += q([(col(row, "beta_mu", k, m) - 1.1) / 1.0 for k in (1, 2, 3) for m in (1, 2)]) + q([col(row, "beta_mu", 4, m) for m in (1, 2)])
    for nm in ("alpha1_c_pr", "alpha1_d_pr", "forget_c_pr", "forget_d_pr"):
        lp += q([col(row, nm, j) for j in range(1, nj + 1)])
    for nm in ("beta_c_pr", "beta_d_pr"):
        lp += q([col(row, nm, k, j) for k in range(1, 5) for j in range(1, nj + 1)])
    sig_a = [col(row, nm, m) for nm in ("sigma_alpha1_c", "sigma_alpha1_d", "sigma_forget_c", "sigma_forget_d") for m in (1, 2)]
    sig_b = [col(row, nm, k, m) for nm in ("sigma_beta_c", "sigma_beta_d") for k in range(1, 5) for m in (1, 2)]
    lp += q(np.array(sig_a) / 0.5) + q(np.array(sig_b) / 0.3) + float(np.log(sig_a).sum() + np.log(sig_b).sum())
    return ll + lp


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", required=True, choices=["risk", "pit", "twostep"])
    ap.add_argument("--posterior-sample", default=None)
    ap.add_argument("--smoke-fit", type=int, default=None, metavar="N",
                    help="instead of --posterior-sample: refit N random participants (100 + 100 iterations) and verify against that fit")
    ap.add_argument("--session", type=int, choices=[1, 2], default=None)
    ap.add_argument("--max-subjects", type=int, default=None)
    ap.add_argument("--subject-seed", type=int, default=20260918)
    ap.add_argument("--twostep-rule", default="all", choices=["all", "legacy"])
    ap.add_argument("--n-draws", type=int, default=6)
    args = ap.parse_args()

    tmp = None
    if args.smoke_fit:
        tmp = tempfile.TemporaryDirectory(prefix="verify_smoke_")
        cmd = [sys.executable, str(REPO / "analysis" / "stan_fitting" / "fit_models.py"), "--task", args.task, "--max-subjects", str(args.smoke_fit),
               "--iter-warmup", "100", "--iter-sampling", "100", "--tag", "verify", "--out-dir", tmp.name, "--posterior-sample-size", "100",
               "--subject-seed", str(args.subject_seed)]
        if args.session:
            cmd += ["--session", str(args.session)]
        run = subprocess.run(cmd, capture_output=True, text=True)   # Stan prints warmup exceptions at extreme starting values; show them only on failure
        if run.returncode:
            sys.exit(f"The smoke fit failed:\n{run.stderr[-3000:]}")
        args.posterior_sample = sorted(Path(tmp.name).glob("*posterior_sample*.tsv.gz"))[-1]
        args.max_subjects = args.smoke_fit
    if not args.posterior_sample:
        ap.error("give --posterior-sample or --smoke-fit")
    sd, ids, data = fm.build_stan_data(args.task, args.session, REPO, args.max_subjects, args.subject_seed, args.twostep_rule)
    joint = args.session is None
    post = pd.read_csv(args.posterior_sample, sep="\t")
    if tmp is not None:
        tmp.cleanup()
    rng = np.random.default_rng(1)
    draws = rng.choice(len(post), size=min(args.n_draws, len(post)), replace=False)
    diffs = []
    for d in draws:
        row = post.iloc[d]
        lp_py = log_posterior(args.task, joint, data, len(ids), row)
        diffs.append(lp_py - float(row["lp__"]))
        print(f"draw {d:4d}: python log posterior {lp_py:14.4f}   lp__ {float(row['lp__']):14.4f}   difference {diffs[-1]:12.6f}")
    spread = float(np.ptp(diffs))
    print(f"\n{args.task} ({'joint' if joint else f'session {args.session}'}), {len(ids)} participants: spread of (Python - lp__) over "
          f"{len(diffs)} draws = {spread:.2e}  ->  {'MATCH' if spread < 0.01 else 'MISMATCH'}")
    sys.exit(0 if spread < 0.01 else 1)


if __name__ == "__main__":
    main()
