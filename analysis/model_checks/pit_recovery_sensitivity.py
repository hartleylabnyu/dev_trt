#!/usr/bin/env python3
"""Pavlovian bias recovery: how much do the results depend on the task structure, the generating population and the feedback?

The recovery of Supplementary Figure S2 refits the whole hierarchy for every batch (hours). This script asks the same question
quickly: every synthetic participant (two sessions) is fitted with the participant-level part of the joint model
(``models/stan/pit/pgng_m3_sh_one.stan``) given FIXED group-level parameters (posterior means of the joint fit). Variants:

    structure         "ideal": one stimulus per trial type, 60 trials each, random order (the structure of the caption of S2);
                      "real": the real stimulus sequences of the task (20 stimuli per session, 10-15 exposures each)
    true parameters   posterior DRAWS of real participants (as in parameter_recovery.py; includes their posterior uncertainty,
                      e.g. about a quarter of the learning rates are below .05) or their posterior MEANS (shrunken)
    feedback          the better outcome follows a correct response with probability .8 (the task) or 1.0

    python analysis/model_checks/pit_recovery_sensitivity.py            # eight variants, 250 synthetic participants each, 3-10 min each

Writes analysis/model_checks/results/pit_recovery_sensitivity.csv (Pearson r of true vs recovered, pooled over sessions).
"""

from __future__ import annotations

import argparse
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "analysis" / "data_prep"))
import parameter_recovery as pr  # noqa: E402
import task_models as tm  # noqa: E402
import trial_data as td  # noqa: E402

STAN_FILE = REPO / "models" / "stan" / "pit" / "pgng_m3_sh_one.stan"
LABEL = {"b1": "beta", "b3": "tau_gain", "b4": "tau_loss", "a1": "eta"}
VARIANTS = [(st, kind, p) for st in ("ideal", "real") for p in (0.8, 1.0) for kind in ("draws", "means")]


def joint_summary() -> pd.Series:
    f = pr.latest(REPO / "data" / "parameter_estimates" / "pit", "pgng_m3_sh_samp10k_summary_*.tsv")
    return pd.read_csv(f, sep="\t", index_col=0)["Mean"]


def true_parameters(kind: str, n: int, rng: np.random.Generator, s: pd.Series) -> pd.DataFrame:
    if kind == "draws":
        return pr.true_pit(n, rng)[0]
    nj = len({i.split(",")[1].rstrip("]") for i in s.index if i.startswith("b1[1,")})
    pick = rng.choice(nj, size=n, replace=n > nj) + 1
    rows = [dict(participant=i, session=m, b1=s[f"b1[{m},{j}]"], b3=s[f"b3[{m},{j}]"], b4=s[f"b4[{m},{j}]"], a1=s[f"a1[{m},{j}]"])
            for i, j in enumerate(pick, start=1) for m in (1, 2)]
    return pd.DataFrame(rows)


def simulate_ideal(truth: pd.DataFrame, rng: np.random.Generator, p_veridical: float, n_per_type: int = 60) -> dict:
    is_win, is_go = np.array([1, 1, 0, 0]), np.array([1, 0, 1, 0])           # Go-to-Win, No-Go-to-Win, Go-to-Avoid-Loss, No-Go-to-Avoid-Loss
    out = {}
    for i, tt in truth.groupby("participant"):
        K, M, Y, R, V = [], [], [], [], []
        for _, t in tt.sort_values("session").iterrows():
            kind = rng.permutation(np.repeat(np.arange(4), n_per_type))
            _, y, r = tm.pit_run(kind + 1, is_win[kind], (t.b1, t.b3, t.b4, t.a1), required_go=is_go[kind], rng=rng, p_veridical=p_veridical)
            K += (kind + 1).tolist(); M += [int(t.session)] * len(kind); Y += y.tolist(); R += r.tolist(); V += is_win[kind].tolist()
        out[int(i)] = dict(N=len(K), K=K, M=M, Y=Y, R=R, V=V)
    return out


def simulate(truth: pd.DataFrame, rng: np.random.Generator, p_veridical: float) -> dict:
    data, _ = td.load_pit(REPO)
    data = data[data["subject"].isin(td.trt_participants("pit", data, REPO))]
    by_pid = {pid: {m: g.sort_values(["block", "trial"]) for m, g in gg.groupby("session")} for pid, gg in data.groupby("subject")}
    pids = sorted(by_pid)
    out = {}
    for i, tt in truth.groupby("participant"):
        tmpl = by_pid[pids[rng.integers(len(pids))]]
        K, M, Y, R, V = [], [], [], [], []
        for _, t in tt.sort_values("session").iterrows():
            g = tmpl[int(t.session)]
            req = (g["action"].to_numpy() == "go").astype(int)
            _, y, r = tm.pit_run(g["K"].to_numpy(), g["V"].to_numpy(), (t.b1, t.b3, t.b4, t.a1), required_go=req, rng=rng, p_veridical=p_veridical)
            K += g["K"].astype(int).tolist(); M += [int(t.session)] * len(g); Y += y.tolist(); R += r.tolist(); V += g["V"].astype(int).tolist()
        out[int(i)] = dict(N=len(K), K=K, M=M, Y=Y, R=R, V=V)
    return out


_MODEL = None


def fit_one(job):
    global _MODEL
    i, d, mu, sg, seed = job
    from cmdstanpy import CmdStanModel

    if _MODEL is None:
        _MODEL = CmdStanModel(stan_file=str(STAN_FILE))
    fit = _MODEL.sample(data=dict(d, theta_mu=mu.tolist(), sigma=sg.tolist()), chains=2, parallel_chains=1, iter_warmup=500, iter_sampling=500,
                        seed=seed + i, show_progress=False, show_console=False)
    return [dict(participant=i, session=m, param=name, recovered=float(fit.stan_variable(name)[:, m - 1].mean())) for name in LABEL for m in (1, 2)]


def run_variant(structure: str, kind: str, p_veridical: float, n: int, seed: int, procs: int, s: pd.Series) -> dict:
    rng = np.random.default_rng(seed)
    mu = np.array([[s[f"theta_mu[{i},{m}]"] for m in (1, 2)] for i in range(1, 5)])
    sg = np.array([[s[f"sigma[{i},{m}]"] for m in (1, 2)] for i in range(1, 5)])
    truth = true_parameters(kind, n, rng, s)
    data = simulate_ideal(truth, rng, p_veridical) if structure == "ideal" else simulate(truth, rng, p_veridical)
    t0 = time.time()
    with Pool(procs) as pool:
        res = pool.map(fit_one, [(i, d, mu, sg, seed) for i, d in data.items()], chunksize=4)
    rec = pd.DataFrame([r for rows in res for r in rows])
    d = truth.melt(id_vars=["participant", "session"], var_name="param", value_name="true").merge(rec, on=["participant", "session", "param"])
    r = {LABEL[p]: float(np.corrcoef(g["true"], g["recovered"])[0, 1]) for p, g in d.groupby("param")}
    eta = truth.set_index(["participant", "session"])["a1"]
    out = dict(structure=structure, true_parameters=kind, p_veridical=p_veridical, n_participants=n, seed=seed, **{f"r_{k}": v for k, v in r.items()},
               mean_r=float(np.mean(list(r.values()))), min_r=float(min(r.values())), max_r=float(max(r.values())),
               share_eta_below_05=float((eta < 0.05).mean()), seconds=round(time.time() - t0))
    print(f"{structure:5s} {kind:5s} feedback {p_veridical:.1f}: " + "  ".join(f"{k} {v:.2f}" for k, v in r.items()) + f"  | mean {out['mean_r']:.3f} range {out['min_r']:.2f}-{out['max_r']:.2f}", flush=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=250, help="synthetic participants per variant")
    ap.add_argument("--seed", type=int, default=20261201)
    ap.add_argument("--procs", type=int, default=4)
    args = ap.parse_args()
    s = joint_summary()
    rows = [run_variant(st, kind, p, args.n, args.seed, args.procs, s) for st, kind, p in VARIANTS]
    out = HERE / "results" / "pit_recovery_sensitivity.csv"
    pd.DataFrame(rows).round(4).to_csv(out, index=False)
    print("Wrote", out)


if __name__ == "__main__":
    main()
