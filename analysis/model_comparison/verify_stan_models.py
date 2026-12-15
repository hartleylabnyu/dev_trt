#!/usr/bin/env python3
"""Check that every Stan model of the model comparison implements the model that was compared.

The cross-validation behind Figure S7 was run in Julia (``julia_sources/``). The Stan files in ``models/stan/`` are the
same models written for MCMC. This script compiles each of them and, for several random parameter values, compares the
log density that CmdStan returns with the log density computed by an independent Python implementation of the Julia
likelihood (same trial loop, same parameter transforms) plus the priors written in the Stan file.

CmdStan drops terms that do not depend on the parameters, so the check is on differences: for every model the log
density at parameter set k minus the log density at parameter set 0 must be the same in Stan and in Python. A model
that differed in any update rule would not pass. (Participant-level rates of RISK and PIT use Stan's ``Phi_approx``
in both implementations; the Julia files use the exact normal CDF, which differs from it by at most 2e-4.)

    python analysis/model_comparison/verify_stan_models.py                 # all 18 models
    python analysis/model_comparison/verify_stan_models.py --task risk     # one task
    python analysis/model_comparison/verify_stan_models.py --models rstd_m6 pgng_m5

It uses session-1 trials of a random subset of participants (``--n-subjects``, default 6) and needs CmdStan.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy import stats
from scipy.special import expit

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "analysis" / "stan_fitting"))
import fit_models as fm  # noqa: E402

# ----------------------------------------------------------------------------------------------------------------------
# Model specifications.  Parameter kinds: b10 = 10 x, b5 = 5 x, phi = Phi_approx(x) (RISK, PIT); two-step: phi = Phi(x),
# pos = exp(x), lin = x.
RISK = {  # name: (participant-level parameters, rate rule, q0 fitted)
    "rstd_m1": (["b1", "a1"], "one", False),
    "rstd_m2": (["b1", "a1", "a2"], "rew", False),
    "rstd_m3": (["b1", "a1", "a2", "q0"], "rew", True),
    "rstd_m6": (["b1", "a1", "a2", "a3", "a4"], "four", False),
    "rstd_m7": (["b1", "a_conf", "a_disc"], "conf", False),
    "rstd_m8": (["b1", "a1", "a2", "a3", "a4", "q0"], "four", True),
    "rstd_m9": (["b1", "a_conf", "a_disc", "q0"], "conf", True),
}
PIT = {  # name: participant-level parameters (kind by name: b1/b2 -> 10 x, tau/b3/b4 -> 5 x, a* -> Phi_approx)
    "pgng_m1": ["b1", "a1"],
    "pgng_m2": ["b1", "tau", "a1"],
    "pgng_m3": ["b1", "b3", "b4", "a1"],
    "pgng_m4": ["b1", "b2", "b3", "b4", "a1"],
    "pgng_m5": ["b1", "b3", "b4", "a1", "a2"],
    "pgng_m6": ["b1", "b2", "b3", "b4", "a1", "a2"],
}
TWOSTEP = {  # name: (file, scalar-rate names, beta names)
    "two_step_mf_single_session": (["alpha1"], ["beta1t", "beta2", "betac"]),
    "two_step_fixed_lambda_single_session": (["alpha1"], ["beta1m", "beta1t", "beta2", "betac"]),
    "two_step_free_lambda_single_session": (["alpha1", "lambda"], ["beta1m", "beta1t", "beta2", "betac"]),
    "two_step_split_rate_single_session": (["alpha1", "alpha2"], ["beta1m", "beta1t", "beta2", "betac"]),
    "two_step_free_forgetting_single_session": (["alpha1", "forget"], ["beta1m", "beta1t", "beta2", "betac"]),
}
SUBDIR = {"risk": "risk", "pit": "pit", "twostep": "twostep"}


def phi_approx(x):
    return expit(0.07056 * np.asarray(x, float) ** 3 + 1.5976 * np.asarray(x, float))


def log1pexp(x):
    return np.logaddexp(0.0, x)


# ----------------------------------------------------------------------------------------------------------------------
# Likelihoods (the Julia functions, trial by trial)
def risk_loglik(Y, K, R, p, rule, q0free):
    q0 = p["q0"] if q0free else 0.5
    Q = {}
    ll = 0.0
    for y, k, r in zip(Y, K, R):
        q = Q.get(k, q0)
        mu = p["b1"] * (q - 0.5)
        ll += y * mu - log1pexp(mu)
        if rule == "one":
            a = p["a1"]
        elif rule == "rew":
            a = p["a1"] if r == 1 else p["a2"]
        elif rule == "conf":
            a = p["a_conf"] if (y == r) else p["a_disc"]
        else:  # four
            a = (p["a1"] if r == 1 else p["a2"]) if y == 1 else (p["a3"] if r == 1 else p["a4"])
        Q[k] = q + a * (r - q)
    return ll


def pit_loglik(Y, K, R, V, p):
    Q = {}
    ll = 0.0
    for y, k, r, v in zip(Y, K, R, V):
        q = Q.setdefault(k, [0.5, 0.5])
        pos = v == 1
        beta = p["b1"] if (pos or "b2" not in p) else p["b2"]
        tau = p["tau"] if "tau" in p else ((p["b3"] if pos else p["b4"]) if "b3" in p else 0.0)
        eta = p["a1"] if (pos or "a2" not in p) else p["a2"]
        mu = beta * (q[1] - q[0]) + tau
        ll += y * mu - log1pexp(mu)
        q[y] += eta * (r - q[y])
    return ll


def twostep_loglik(c1, c2, st, r, p, model):
    a1 = p["alpha1"]
    a2 = p.get("alpha2", a1)           # stage-2 learning rate and decay (TS-splitrate only differs)
    lam = p.get("lambda", 1.0)
    forget1 = p["forget"] if "forget" in p else a1
    forget2 = p["forget"] if "forget" in p else a2
    b1m = p.get("beta1m", 0.0)
    qt1 = np.zeros(2)
    qt2 = np.zeros((2, 2))
    tc = np.zeros((2, 2), int)
    pc = 0.0
    ll = 0.0
    for A1, A2, S2, Rw in zip(c1, c2, st, r):
        S = S2 - 1
        common = (tc[0, 0] + tc[1, 1] - tc[0, 1] - tc[1, 0]) > 0
        qm1 = qt2[0].max() if common else qt2[1].max()
        qm2 = qt2[1].max() if common else qt2[0].max()
        mu1 = b1m * (qm2 - qm1) + p["beta1t"] * (qt1[1] - qt1[0]) + p["betac"] * pc
        ll += A1 * mu1 - log1pexp(mu1)
        pc = 2 * A1 - 1
        tc[A1, S] += 1
        mu2 = p["beta2"] * (qt2[S, 1] - qt2[S, 0])
        ll += A2 * mu2 - log1pexp(mu2)
        old = qt2[S, A2]
        qt1[A1] = qt1[A1] * (1 - a1) + a1 * old + lam * a1 * (Rw - old)
        qt2[S, A2] = qt2[S, A2] * (1 - a2) + a2 * Rw
        qt1[1 - A1] *= 1 - forget1
        qt2[S, 1 - A2] *= 1 - forget2
        qt2[1 - S] *= 1 - forget2
    return ll


# ----------------------------------------------------------------------------------------------------------------------
def risk_pit_logdensity(task, names, theta_mu, theta_pr, sigma, data, nj, spec, prior_sd_mu):
    P = len(names)
    lp = float(stats.norm.logpdf(theta_mu, 0, prior_sd_mu).sum() + stats.norm.logpdf(theta_pr).sum()
               + stats.t.logpdf(sigma, df=3).sum())
    ll = 0.0
    J = np.asarray(data["J"])
    for j in range(1, nj + 1):
        m = J == j
        raw = theta_mu + sigma * theta_pr[:, j - 1]
        p = {}
        for i, nm in enumerate(names):
            if nm in ("b1", "b2"):
                p[nm] = raw[i] * 10
            elif nm in ("tau", "b3", "b4"):
                p[nm] = raw[i] * 5
            else:
                p[nm] = float(phi_approx(raw[i]))
        Y, K, R = (np.asarray(data[c])[m] for c in ("Y", "K", "R"))
        if task == "risk":
            ll += risk_loglik(Y, K, R, p, spec[1], spec[2])
        else:
            ll += pit_loglik(Y, K, R, np.asarray(data["V"])[m], p)
    return ll + lp


def twostep_logdensity(rates, betas, theta, data, ns, model):
    mu_a, pr_a, sd_a = theta["alpha_mu"], theta["alpha_pr"], theta["sigma_alpha"]
    beta_mu, beta_pr, sigma_beta = theta["beta_mu"], theta["beta_pr"], theta["sigma_beta"]
    nb = len(betas)
    lp = float(stats.norm.logpdf(mu_a, 0, 1.5).sum() + stats.norm.logpdf(pr_a).sum() + stats.halfnorm.logpdf(sd_a, scale=0.5).sum())
    lp += float(stats.norm.logpdf(beta_mu[: nb - 1], 1.1, 1.0).sum() + stats.norm.logpdf(beta_mu[nb - 1], 0, 1.0)
                + stats.norm.logpdf(beta_pr).sum() + stats.halfnorm.logpdf(sigma_beta, scale=0.3).sum())
    subj = np.asarray(data["subj"])
    ll = 0.0
    for s in range(1, ns + 1):
        m = subj == s
        p = {}
        for i, nm in enumerate(rates):
            p[nm] = float(stats.norm.cdf(mu_a[i] + sd_a[i] * pr_a[i, s - 1]))
        for i, nm in enumerate(betas):
            x = beta_mu[i] + sigma_beta[i] * beta_pr[i, s - 1]
            p[nm] = x if nm == "betac" else float(np.exp(x))
        ll += twostep_loglik(*(np.asarray(data[c])[m] for c in ("c1", "c2", "st", "r")), p, model)
    return ll + lp


def stan_lp(model, params, data):
    out = model.log_prob(params, data=data, jacobian=False, sig_figs=18)
    return float(out["lp__"].iloc[0])


def check(task, name, stan_file, n_subjects, n_sets, seed, tol, workdir, no_pch=False):
    from cmdstanpy import CmdStanModel

    rng = np.random.default_rng(seed)
    data, ids, _ = fm.build_stan_data(task, 1, REPO, n_subjects, 20260918)
    nj = len(ids) if task == "twostep" else int(max(data["J"]))
    tmp = Path(workdir) / stan_file.name
    shutil.copy(stan_file, tmp)
    model = CmdStanModel(stan_file=str(tmp), cpp_options={"PRECOMPILED_HEADERS": "false"} if no_pch else None)
    py, st = [], []
    for _ in range(n_sets):
        if task in ("risk", "pit"):
            names = RISK[name][0] if task == "risk" else PIT[name]
            spec = RISK.get(name)
            P = len(names)
            mu = rng.normal(0, 0.6, P)
            pr = rng.normal(0, 1, (P, nj))
            sg = 0.15 + rng.random(P) * 0.6
            st.append(stan_lp(model, {"theta_mu": mu, "theta_pr": pr, "sigma": sg}, data))
            py.append(risk_pit_logdensity(task, names, mu, pr, sg, data, nj, spec, 2.0 if task == "risk" else 1.0))
        else:
            rates, betas = TWOSTEP[name]
            mu_a = rng.normal(0, 0.6, len(rates))
            pr_a = rng.normal(0, 1, (len(rates), nj))
            sd_a = 0.15 + rng.random(len(rates)) * 0.5
            b_mu = rng.normal(0.8, 0.3, len(betas))
            b_mu[-1] = rng.normal(0, 0.3)
            b_pr = rng.normal(0, 1, (len(betas), nj))
            sd_b = 0.1 + rng.random(len(betas)) * 0.3
            names = [r for r in rates]
            pars = {"alpha1_mu": mu_a[0], "alpha1_pr": pr_a[0], "sigma_alpha1": sd_a[0],
                    "beta_mu": b_mu, "beta_pr": b_pr, "sigma_beta": sd_b}
            for i, nm in enumerate(rates[1:], 1):
                key = "forget" if nm == "forget" else nm
                pars[f"{key}_mu"], pars[f"{key}_pr"], pars[f"sigma_{key}"] = mu_a[i], pr_a[i], sd_a[i]
            st.append(stan_lp(model, pars, data))
            py.append(twostep_logdensity(rates, betas, dict(alpha_mu=mu_a, alpha_pr=pr_a, sigma_alpha=sd_a, beta_mu=b_mu,
                                                            beta_pr=b_pr, sigma_beta=sd_b), data, nj, name))
    d_st = np.array(st[1:]) - st[0]
    d_py = np.array(py[1:]) - py[0]
    err = float(np.max(np.abs(d_st - d_py)))
    return err, float(np.max(np.abs(d_st)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", choices=["risk", "pit", "twostep"], nargs="*", default=["risk", "pit", "twostep"])
    ap.add_argument("--models", nargs="*", default=None, help="Model file stems (default: all of the chosen tasks).")
    ap.add_argument("--n-subjects", type=int, default=6)
    ap.add_argument("--n-sets", type=int, default=4, help="Random parameter sets per model (differences are taken against the first).")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--tol", type=float, default=1e-6)
    ap.add_argument("--no-pch", action="store_true", help="Compile without CmdStan's precompiled headers (needed after an operating-system update; slower).")
    args = ap.parse_args()

    todo = []
    for task in args.task:
        table = {"risk": RISK, "pit": PIT, "twostep": TWOSTEP}[task]
        for name in table:
            if args.models is None or name in args.models:
                todo.append((task, name, REPO / "models" / "stan" / SUBDIR[task] / f"{name}.stan"))
    failed = 0
    with tempfile.TemporaryDirectory() as wd:
        print(f"{'model':45s} {'max |Δlp Stan − Python|':>24s} {'(max |Δlp|)':>14s}")
        for task, name, f in todo:
            err, scale = check(task, name, f, args.n_subjects, args.n_sets, args.seed, args.tol, wd, args.no_pch)
            ok = err < args.tol
            failed += not ok
            print(f"{name:45s} {err:24.3e} {scale:14.1f}   {'OK' if ok else 'MISMATCH'}")
    if failed:
        sys.exit(f"{failed} model(s) do not match the Python implementation")
    print("All models match.")


if __name__ == "__main__":
    main()
