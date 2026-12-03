#!/usr/bin/env python3
"""Parameter recovery of the three models (Supplementary Figures S1-S3).

For each task, synthetic participants are generated with known parameters, their choices are simulated from the model
on the task's own trial structure, the Stan model of the reliability analysis is refit to the synthetic data, and the
posterior means are compared with the true values.

    risk     S1  true parameters = session-specific values of real participants in shared draws of the joint posterior
                 (rstd_m9_sh; both sessions pooled), one 240-trial session each, simulated on the real deck/outcome sequences;
                 refit: single-session model rstd_m9
    pit      S2  true parameters = values of real participants in shared draws of the joint posterior (pgng_m3_sh), two
                 sessions of 240 trials in the simplified structure of the caption (four trial types = four stimuli, 60 trials
                 each, in random order), outcomes by the task's rule (80% veridical); refit: joint model pgng_m3_sh
    pit_real S2b same model and refit using the task's real stimulus sequences (20 stimuli per session)
    twostep  S3  true parameters drawn independently from the hierarchical posterior of the fitted model (group means and
                 standard deviations of two_step_free_forgetting_nc), two sessions of 200 trials in the task's environment
                 (fixed reward schedule masterprob4.csv, 70/30 transitions); refit: joint model

    python analysis/model_checks/parameter_recovery.py --task risk --n 500 --iter-warmup 1000 --iter-sampling 1000
    python analysis/model_checks/parameter_recovery.py --task pit --smoke        # 20 participants, 150 + 150 iterations

Outputs: analysis/model_checks/results/recovery_<task>_{subject_level,summary}.csv, recovery_<task>_metadata.json and
outputs/figures/figS{1,2,2b,3}_<task>_recovery.{png,pdf}.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from scipy.stats import norm  # noqa: E402

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "analysis" / "data_prep"))
sys.path.insert(0, str(REPO / "analysis" / "stan_fitting"))
import fit_models as fm  # noqa: E402
import task_models as tm  # noqa: E402
import trial_data as td  # noqa: E402

PARAMS = {
    "risk": [("b1", "$\\beta$"), ("q0", "Q$_0$"), ("a_conf", "$\\eta_{confirm}$"), ("a_disc", "$\\eta_{disconfirm}$")],
    "pit": [("b1", "$\\beta$"), ("b3", "$\\tau_{gain}$"), ("b4", "$\\tau_{loss}$"), ("a1", "$\\eta$")],
    "pit_real": [("b1", "$\\beta$"), ("b3", "$\\tau_{gain}$"), ("b4", "$\\tau_{loss}$"), ("a1", "$\\eta$")],
    "twostep": [("beta1m", "$\\beta_{MB}$"), ("beta1t", "$\\beta_{MF}$"), ("alpha1", "$\\eta$"), ("forget", "$\\phi$"),
                ("betac", "$\\beta_c$"), ("beta2", "$\\beta_2$")],
}
FIGURE = {"risk": "figS1_risk_recovery", "pit": "figS2_pit_recovery", "pit_real": "figS2b_pit_realstimuli_recovery", "twostep": "figS3_twostep_recovery"}
STAN = {"risk": "rstd_m9.stan", "pit": "pgng_m3_sh.stan", "pit_real": "pgng_m3_sh.stan", "twostep": "two_step_free_forgetting_nc.stan"}
SESSIONS = {"risk": 1, "pit": 2, "pit_real": 2, "twostep": 2}     # sessions per synthetic participant


def latest(directory: Path, pattern: str) -> Path | None:
    hits = sorted(directory.glob(pattern), key=lambda p: "_".join(p.name.split("_")[-2:]))
    return hits[-1] if hits else None


# --------------------------------------------------------------------------------------------------- true parameters
def true_risk(n: int, rng: np.random.Generator, n_draws: int = 4):
    f = latest(REPO / "data" / "parameter_estimates" / "risk", "rstd_m9_sh_samp10k_posterior_sample_*.tsv.gz")
    post = pd.read_csv(f, sep="\t")
    nj = len({c.split(",")[1].rstrip("]") for c in post.columns if c.startswith("b1[1,")})
    draws = rng.choice(len(post), size=n_draws, replace=False)
    pool = [(d, j, m) for d in draws for j in range(1, nj + 1) for m in (1, 2)]
    pick = rng.choice(len(pool), size=n, replace=False)
    rows = []
    for i, k in enumerate(pick, start=1):
        d, j, m = pool[k]
        r = post.iloc[d]
        rows.append(dict(participant=i, session=1, b1=r[f"b1[{m},{j}]"], q0=r[f"q0[{m},{j}]"], a_conf=r[f"a_conf[{m},{j}]"], a_disc=r[f"a_disc[{m},{j}]"]))
    return pd.DataFrame(rows), f.name


def true_pit(n: int, rng: np.random.Generator, n_draws: int = 4, sample_path: str | None = None):
    d = REPO / "data" / "parameter_estimates" / "pit"
    f = Path(sample_path) if sample_path else latest(d, "pgng_m3_sh_samp10k_posterior_sample_*.tsv.gz")
    rows = []
    if f is not None and f.exists():
        post = pd.read_csv(f, sep="\t")
        nj = len({c.split(",")[1].rstrip("]") for c in post.columns if c.startswith("b1[1,")})
        draws = rng.choice(len(post), size=n_draws, replace=False)
        pool = [(dd, j) for dd in draws for j in range(1, nj + 1)]
        pick = rng.choice(len(pool), size=n, replace=False)
        for i, k in enumerate(pick, start=1):
            dd, j = pool[k]
            r = post.iloc[dd]
            for m in (1, 2):
                rows.append(dict(participant=i, session=m, b1=r[f"b1[{m},{j}]"], b3=r[f"b3[{m},{j}]"], b4=r[f"b4[{m},{j}]"], a1=r[f"a1[{m},{j}]"]))
        return pd.DataFrame(rows), f.name
    # fallback: posterior means of the newest joint fit (no draws available)
    s = latest(d, "pgng_m3_sh_samp10k_summary_*.tsv")
    mean = pd.read_csv(s, sep="\t", index_col=0)["Mean"]
    nj = len({i.split(",")[1].rstrip("]") for i in mean.index if i.startswith("b1[1,")})
    pick = rng.choice(nj, size=n, replace=n > nj) + 1
    for i, j in enumerate(pick, start=1):
        for m in (1, 2):
            rows.append(dict(participant=i, session=m, b1=mean[f"b1[{m},{j}]"], b3=mean[f"b3[{m},{j}]"], b4=mean[f"b4[{m},{j}]"], a1=mean[f"a1[{m},{j}]"]))
    print("WARNING: no PIT posterior sample found; true parameters are posterior means of", s.name)
    return pd.DataFrame(rows), s.name + " (posterior means)"


def true_twostep(n: int, rng: np.random.Generator):
    s = latest(REPO / "data" / "parameter_estimates" / "twostep", "twostep_freeforget_samp10k_summary_*.tsv")
    mean = pd.read_csv(s, sep="\t", index_col=0)["Mean"]
    g = lambda name: float(mean[name])
    rows = []
    for i in range(1, n + 1):
        zc, zd = rng.standard_normal(6), rng.standard_normal(6)
        for m in (1, 2):
            sign = -1.0 if m == 1 else 1.0
            lat = [
                g(f"alpha1_mu[{m}]") + g(f"sigma_alpha1_c[{m}]") * zc[0] + sign * g(f"sigma_alpha1_d[{m}]") * zd[0],
                g(f"forget_mu[{m}]") + g(f"sigma_forget_c[{m}]") * zc[1] + sign * g(f"sigma_forget_d[{m}]") * zd[1],
            ] + [g(f"beta_mu[{k},{m}]") + g(f"sigma_beta_c[{k},{m}]") * zc[1 + k] + sign * g(f"sigma_beta_d[{k},{m}]") * zd[1 + k] for k in (1, 2, 3, 4)]
            a1_, f_, b1m, b1t, b2, bc = tm.twostep_params_from_latent([lat[0], lat[1], lat[2], lat[3], lat[4], lat[5]])
            rows.append(dict(participant=i, session=m, alpha1=a1_, forget=f_, beta1m=b1m, beta1t=b1t, beta2=b2, betac=bc))
    return pd.DataFrame(rows), s.name


# -------------------------------------------------------------------------------------------------------- simulation
def simulate_risk(truth: pd.DataFrame, rng: np.random.Generator):
    data, _ = td.load_risk(REPO)
    data = data[data["subject"].isin(td.trt_participants("risk", data, REPO))]      # the analysed participants: complete 240-trial sessions
    tmpl = [g.sort_values(["block", "trial"]) for _, g in data.groupby(["subject", "session"])]
    assert all(len(g) == 240 for g in tmpl)
    J, K, Y, R = [], [], [], []
    for _, t in truth.iterrows():
        g = tmpl[rng.integers(len(tmpl))]
        p, y = tm.risk_run(g["K"].to_numpy(), g["R"].to_numpy(), (t.b1, t.q0, t.a_conf, t.a_disc), rng=rng)
        J += [int(t.participant)] * len(g)
        K += g["K"].astype(int).tolist()
        Y += y.tolist()
        R += g["R"].astype(int).tolist()
    return dict(N=len(J), J=J, K=K, Y=Y, R=R)


def simulate_pit_ideal(truth: pd.DataFrame, rng: np.random.Generator, n_per_type: int = 60):
    """Two sessions of 4 x 60 trials: one stimulus per trial type (Go-to-Win, No-Go-to-Win, Go-to-Avoid-Loss, No-Go-to-Avoid-Loss), random order."""
    is_win, is_go = np.array([1, 1, 0, 0]), np.array([1, 0, 1, 0])
    J, K, M, Y, R, V = [], [], [], [], [], []
    for i, tt in truth.groupby("participant"):
        for _, t in tt.sort_values("session").iterrows():
            kind = rng.permutation(np.repeat(np.arange(4), n_per_type))
            _, y, r = tm.pit_run(kind + 1, is_win[kind], (t.b1, t.b3, t.b4, t.a1), required_go=is_go[kind], rng=rng)
            J += [int(i)] * len(kind)
            M += [int(t.session)] * len(kind)
            K += (kind + 1).tolist()
            Y += y.tolist()
            R += r.tolist()
            V += is_win[kind].tolist()
    return dict(N=len(J), J=J, K=K, M=M, Y=Y, R=R, V=V)


def simulate_pit(truth: pd.DataFrame, rng: np.random.Generator):
    data, _ = td.load_pit(REPO)
    data = data[data["subject"].isin(td.trt_participants("pit", data, REPO))]       # the analysed participants: complete 240-trial sessions
    by_pid = {pid: {m: g.sort_values(["block", "trial"]) for m, g in gg.groupby("session")} for pid, gg in data.groupby("subject")}
    assert all(len(g) == 240 for tm_ in by_pid.values() for g in tm_.values())
    pids = sorted(by_pid)
    J, K, M, Y, R, V = [], [], [], [], [], []
    for i, tt in truth.groupby("participant"):
        tmpl = by_pid[pids[rng.integers(len(pids))]]
        for _, t in tt.sort_values("session").iterrows():
            g = tmpl[int(t.session)]
            req = (g["action"].to_numpy() == "go").astype(int)
            p, y, r = tm.pit_run(g["K"].to_numpy(), g["V"].to_numpy(), (t.b1, t.b3, t.b4, t.a1), required_go=req, rng=rng)
            J += [int(i)] * len(g)
            M += [int(t.session)] * len(g)
            K += g["K"].astype(int).tolist()
            Y += y.tolist()
            R += r.tolist()
            V += g["V"].astype(int).tolist()
    return dict(N=len(J), J=J, K=K, M=M, Y=Y, R=R, V=V)


def simulate_twostep(truth: pd.DataFrame, rng: np.random.Generator, n_trials: int = 200):
    mp = pd.read_csv(REPO / "tasks" / "pavlovia" / "source" / "two-step" / "fixed" / "masterprob4.csv").to_numpy()[:n_trials]
    subj, ses, c1, c2, st, r = [], [], [], [], [], []
    for i, tt in truth.groupby("participant"):
        for _, t in tt.sort_values("session").iterrows():
            flip = rng.integers(0, 2, size=2)                       # which alien of a planet carries which schedule column
            rp = np.empty((n_trials, 2, 2))
            for s in range(2):
                for a in range(2):
                    rp[:, s, a] = mp[:, 2 * s + (a ^ flip[s])]
            o = tm.twostep_run((t.alpha1, t.forget, t.beta1m, t.beta1t, t.beta2, t.betac), reward_prob=rp, rng=rng, n_trials=n_trials)
            subj += [int(i)] * n_trials
            ses += [int(t.session)] * n_trials
            c1 += o["c1"].tolist(); c2 += o["c2"].tolist(); st += o["st"].tolist(); r += o["r"].tolist()
    return dict(N=len(subj), NS=int(truth["participant"].max()), M=2, subj=subj, session=ses, c1=c1, c2=c2, st=st, r=r)


# ------------------------------------------------------------------------------------------------------------- fit
def fit_and_extract(task: str, stan_data: dict, args) -> pd.DataFrame:
    from cmdstanpy import CmdStanModel

    stan_file = REPO / "models" / "stan" / task.split("_")[0] / STAN[task]
    kw = dict(adapt_delta=args.adapt_delta)
    if args.max_treedepth:
        kw["max_treedepth"] = args.max_treedepth
    if args.keep_csv:
        Path(args.keep_csv).mkdir(parents=True, exist_ok=True)
        kw["output_dir"] = args.keep_csv
    model = CmdStanModel(stan_file=str(stan_file))
    fit = model.sample(data=stan_data, chains=args.chains, parallel_chains=min(args.chains, 4), iter_warmup=args.iter_warmup,
                       iter_sampling=args.iter_sampling, seed=args.seed, show_progress=True, **kw)
    return extract(task, fit)


def extract(task: str, fit) -> pd.DataFrame:
    """Posterior means and 95% intervals of the session-specific parameters of a CmdStanMCMC fit."""
    summ = fit.summary()
    rhat = pd.to_numeric(summ["R_hat"], errors="coerce")
    sv = fit.method_variables()
    print(f"max R-hat {rhat.max():.3f}; divergent {int(np.sum(sv['divergent__']))}")
    rows = []
    for name, _ in PARAMS[task]:
        a = fit.stan_variable(name)
        if task == "risk":                               # (draws, NJ)
            idx = [(j, 1, a[:, j]) for j in range(a.shape[1])]
        elif task.startswith("pit"):                     # (draws, 2, NJ)
            idx = [(j, m, a[:, m - 1, j]) for m in (1, 2) for j in range(a.shape[2])]
        else:                                            # (draws, NS, M)
            idx = [(j, m, a[:, j, m - 1]) for m in (1, 2) for j in range(a.shape[1])]
        for j, m, x in idx:
            rows.append(dict(participant=j + 1, session=m, param=name, recovered=float(x.mean()), lo=float(np.quantile(x, 0.025)), hi=float(np.quantile(x, 0.975))))
    out = pd.DataFrame(rows)
    out.attrs["max_rhat"] = float(rhat.max())
    # the group-level scale parameters of the session-common / session-divergent components are only weakly identified (a ridge),
    # which inflates R-hat in short chains without affecting the participant-level parameters that are compared with the truth
    part = rhat[[i for i in rhat.index if any(str(i).startswith(n + "[") for n, _ in PARAMS[task])]]
    out.attrs["max_rhat_participant_parameters"] = float(part.max())
    out.attrs["n_divergent"] = int(np.sum(sv["divergent__"]))
    return out


# --------------------------------------------------------------------------------------------------------- summary
def summarize(task: str, truth: pd.DataFrame, rec: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    long = truth.melt(id_vars=["participant", "session"], var_name="param", value_name="true")
    d = long.merge(rec, on=["participant", "session", "param"])
    return d, summary_table(task, d)


def summary_table(task: str, d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, label in PARAMS[task]:
        g = d[d.param == name]
        row = dict(parameter=name, n=len(g), pearson_r=float(np.corrcoef(g["true"], g["recovered"])[0, 1]),
                   spearman_rho=float(stats.spearmanr(g["true"], g["recovered"]).statistic),
                   bias=float((g["recovered"] - g["true"]).mean()), rmse=float(np.sqrt(((g["recovered"] - g["true"]) ** 2).mean())),
                   coverage95=float(((g["true"] >= g["lo"]) & (g["true"] <= g["hi"])).mean()))
        for m in (1, 2):
            gm = g[g.session == m]
            if len(gm) > 2:
                row[f"pearson_r_session{m}"] = float(np.corrcoef(gm["true"], gm["recovered"])[0, 1])
        rows.append(row)
    return pd.DataFrame(rows)


def make_figure(task: str, d: pd.DataFrame, summ: pd.DataFrame, out_dir: Path):
    params = PARAMS[task]
    ncol = 3 if len(params) == 6 else 2
    nrow = int(np.ceil(len(params) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(3.6 * ncol, 3.5 * nrow))
    axes = np.atleast_1d(axes).ravel()
    for ax, (name, label) in zip(axes, params):
        g = d[d.param == name]
        ax.scatter(g["true"], g["recovered"], s=9, alpha=0.45, color="#3b6ea8", edgecolor="none")
        lo, hi = min(g["true"].min(), g["recovered"].min()), max(g["true"].max(), g["recovered"].max())
        pad = 0.04 * (hi - lo)
        ax.plot([lo - pad, hi + pad], [lo - pad, hi + pad], "k--", lw=1)
        b, a = np.polyfit(g["true"], g["recovered"], 1)
        xs = np.linspace(g["true"].min(), g["true"].max(), 100)
        res = g["recovered"] - (a + b * g["true"])
        se = np.sqrt((res**2).sum() / (len(g) - 2) * (1 / len(g) + (xs - g["true"].mean()) ** 2 / ((g["true"] - g["true"].mean()) ** 2).sum()))
        ax.fill_between(xs, a + b * xs - 1.96 * se, a + b * xs + 1.96 * se, color="#d95f02", alpha=0.25, lw=0)
        ax.plot(xs, a + b * xs, color="#d95f02", lw=1.8)
        r = float(summ.loc[summ.parameter == name, "pearson_r"].iloc[0])
        ax.set_title(f"{label}   r = {r:.2f}", fontsize=11)
        ax.set_xlabel("True", fontsize=9)
        ax.set_ylabel("Recovered (posterior mean)", fontsize=9)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
    for ax in axes[len(params):]:
        ax.axis("off")
    fig.tight_layout()
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = FIGURE[task]
    fig.savefig(out_dir / f"{stem}.png", dpi=300)
    fig.savefig(out_dir / f"{stem}.pdf")
    plt.close(fig)
    print("Saved", out_dir / f"{stem}.png")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", required=True, choices=list(PARAMS))
    ap.add_argument("--n", type=int, default=500, help="synthetic participants")
    ap.add_argument("--chains", type=int, default=4)
    ap.add_argument("--iter-warmup", type=int, default=1000)
    ap.add_argument("--iter-sampling", type=int, default=1000)
    ap.add_argument("--adapt-delta", type=float, default=0.9)
    ap.add_argument("--max-treedepth", type=int, default=None)
    ap.add_argument("--seed", type=int, default=20261101)
    ap.add_argument("--truth-sample", default=None, help="PIT: posterior-sample file to draw the true parameters from")
    ap.add_argument("--tag", default="", help="suffix of the result files")
    ap.add_argument("--smoke", action="store_true", help="20 participants, 150 + 150 iterations (not for reporting)")
    ap.add_argument("--keep-csv", default=None, metavar="DIR", help="keep CmdStan's output files (one per chain) in DIR")
    ap.add_argument("--fit-csv", nargs="+", default=None, metavar="FILE",
                    help="do not sample: read these CmdStan output files instead (e.g. the chains of a batch that was stopped because one chain "
                         "stayed in warm-up for hours); the true parameters and data are regenerated from --seed")
    ap.add_argument("--simulate-only", action="store_true")
    ap.add_argument("--figure-only", action="store_true", help="redraw the figure from the saved result files")
    ap.add_argument("--combine", nargs="+", metavar="TAG", default=None,
                    help="pool independent batches (runs with --tag TAG and different --seed) into one summary and figure")
    args = ap.parse_args()
    if args.smoke:
        args.n, args.iter_warmup, args.iter_sampling, args.tag = 20, 150, 150, args.tag or "smoke"
    rng = np.random.default_rng(args.seed)
    task = args.task
    if args.combine:
        res = HERE / "results"
        parts, metas = [], []
        for k, tag in enumerate(args.combine):
            part = pd.read_csv(res / f"recovery_{task}_{tag}_subject_level.csv")
            part["participant"] = part["participant"] + 100000 * k          # participant ids are only unique within a batch
            parts.append(part)
            metas.append(json.loads((res / f"recovery_{task}_{tag}_metadata.json").read_text()))
        d = pd.concat(parts, ignore_index=True)
        summ = summary_table(task, d)
        d.round(5).to_csv(res / f"recovery_{task}_subject_level.csv", index=False)
        summ.round(4).to_csv(res / f"recovery_{task}_summary.csv", index=False)
        meta = dict(task=task, batches=metas, n_synthetic=int(sum(m["n_synthetic"] for m in metas)), mean_pearson_r=float(summ["pearson_r"].mean()),
                    min_pearson_r=float(summ["pearson_r"].min()), max_pearson_r=float(summ["pearson_r"].max()),
                    max_rhat=max(m["max_rhat"] for m in metas), n_divergent=sum(m["n_divergent"] for m in metas))
        part = [m["max_rhat_participant_parameters"] for m in metas if "max_rhat_participant_parameters" in m]
        if part:
            meta["max_rhat_participant_parameters"] = max(part)
        (res / f"recovery_{task}_metadata.json").write_text(json.dumps(meta, indent=2))
        print(summ.round(3).to_string(index=False))
        print(f"\npooled over {meta['n_synthetic']} synthetic participants: mean r = {meta['mean_pearson_r']:.3f} (range {meta['min_pearson_r']:.2f}-{meta['max_pearson_r']:.2f})")
        make_figure(task, d, summ, REPO / "outputs" / "figures")
        return
    if args.figure_only:
        res = HERE / "results"
        suffix = f"_{args.tag}" if args.tag else ""
        d = pd.read_csv(res / f"recovery_{task}{suffix}_subject_level.csv")
        summ = pd.read_csv(res / f"recovery_{task}{suffix}_summary.csv")
        make_figure(task, d, summ, REPO / "outputs" / "figures")
        return
    t0 = time.time()
    if task == "risk":
        truth, src = true_risk(args.n, rng)
    elif task.startswith("pit"):
        truth, src = true_pit(args.n, rng, sample_path=args.truth_sample)
    else:
        truth, src = true_twostep(args.n, rng)
    sim = {"risk": simulate_risk, "pit": simulate_pit_ideal, "pit_real": simulate_pit, "twostep": simulate_twostep}[task]
    stan_data = sim(truth, rng)
    print(f"{task}: {args.n} synthetic participants x {SESSIONS[task]} session(s), {stan_data['N']} trials; true parameters from {src}; simulated in {time.time() - t0:.0f} s")
    if args.simulate_only:
        return
    t1 = time.time()
    if args.fit_csv:
        from cmdstanpy import from_csv

        fit = from_csv(args.fit_csv)
        args.chains = len(args.fit_csv)
        rec = extract(task, fit)
    else:
        rec = fit_and_extract(task, stan_data, args)
    d, summ = summarize(task, truth, rec)
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    suffix = f"_{args.tag}" if args.tag else ""
    d.round(5).to_csv(res / f"recovery_{task}{suffix}_subject_level.csv", index=False)
    summ.round(4).to_csv(res / f"recovery_{task}{suffix}_summary.csv", index=False)
    meta = dict(task=task, n_synthetic=args.n, sessions=SESSIONS[task], n_trials=stan_data["N"], true_parameters_from=src, stan_file=STAN[task],
                chains=args.chains, chains_read_from_files=bool(args.fit_csv), iter_warmup=args.iter_warmup, iter_sampling=args.iter_sampling, adapt_delta=args.adapt_delta, seed=args.seed,
                max_rhat=rec.attrs["max_rhat"], max_rhat_participant_parameters=rec.attrs["max_rhat_participant_parameters"], n_divergent=rec.attrs["n_divergent"], mean_pearson_r=float(summ["pearson_r"].mean()),
                min_pearson_r=float(summ["pearson_r"].min()), max_pearson_r=float(summ["pearson_r"].max()), fit_seconds=round(time.time() - t1),
                python=platform.python_version(), platform=platform.platform())
    (res / f"recovery_{task}{suffix}_metadata.json").write_text(json.dumps(meta, indent=2))
    print(summ.round(3).to_string(index=False))
    print(f"\nmean r = {meta['mean_pearson_r']:.3f}  (range {meta['min_pearson_r']:.2f}-{meta['max_pearson_r']:.2f}); fit took {meta['fit_seconds']} s")
    if not args.smoke:
        make_figure(task, d, summ, REPO / "outputs" / "figures")
    else:
        make_figure(task, d, summ, Path("/tmp") / "smoke_figures")


if __name__ == "__main__":
    main()
