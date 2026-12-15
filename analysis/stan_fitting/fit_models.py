#!/usr/bin/env python3
"""Fit the manuscript's Stan models (all three tasks, joint or single-session).

Joint (both sessions; used for Spearman rho, ICC(C,1), and the age-moderation tests):
    risk     models/stan/risk/rstd_m9_sh.stan
    pit      models/stan/pit/pgng_m3_sh.stan
    twostep  models/stan/twostep/two_step_free_forgetting_nc.stan

Single-session (``--session 1`` or ``--session 2``; fitted independently, used for the
attenuation-corrected correlation):
    risk     models/stan/risk/rstd_m9.stan
    pit      models/stan/pit/pgng_m3.stan
    twostep  models/stan/twostep/two_step_free_forgetting_single_session.stan

Comparison models (``--model``, with ``--session``): any other model of the model comparison (Figure S7), e.g.
``--task risk --session 1 --model rstd_m6`` or ``--task twostep --session 1 --model two_step_free_lambda_single_session``.
The file names are listed in models/stan/README.md.

All trial data come from analysis/data_prep/trial_data.py, so every fit uses the same
cleaned data and the same participant list (participants with clean data in both sessions).

Outputs, in data/parameter_estimates/<task>/ (``--out-dir`` to change):
    <stem>_summary_<timestamp>.tsv    posterior summary (mean, sd, 2.5/50/97.5%, R-hat)
    <stem>_subjects_<timestamp>.csv   participant id <-> Stan index map
    <stem>_metadata_<timestamp>.json  data/model checksums, sampler settings, diagnostics
    <stem>_posterior_sample_<timestamp>.tsv.gz
                                      evenly thinned posterior draws (default 400 rows, all
                                      parameters; used by the parameter-recovery scripts)
    <stem>_draws_<timestamp>.tsv.gz   only with --save-draws (all draws; large, not tracked)

Example (production settings used for the manuscript):
    python analysis/stan_fitting/fit_models.py --task risk --tag samp10k \
        --chains 4 --iter-warmup 5000 --iter-sampling 10000
    python analysis/stan_fitting/fit_models.py --task risk --session 1 --tag samp10k
Smoke test (fast; not for reporting): add --max-subjects 20 --iter-warmup 150 --iter-sampling 150
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from cmdstanpy import CmdStanModel, cmdstan_version

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data_prep"))
import trial_data as td  # noqa: E402

REPO = Path(__file__).resolve().parents[2]

MODELS = {
    "risk": dict(joint="rstd_m9_sh.stan", single="rstd_m9.stan", stem_joint="rstd_m9_sh", stem_single="rstd_m9"),
    "pit": dict(joint="pgng_m3_sh.stan", single="pgng_m3.stan", stem_joint="pgng_m3_sh", stem_single="pgng_m3"),
    "twostep": dict(
        joint="two_step_free_forgetting_nc.stan",
        single="two_step_free_forgetting_single_session.stan",
        stem_joint="twostep_freeforget",
        stem_single="twostep_freeforget",
    ),
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_json(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def git_commit(repo: Path) -> str | None:
    try:
        return subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def build_stan_data(task: str, session: int | None, repo: Path, max_subjects: int | None, subject_seed: int,
                    twostep_rule: str = "all"):
    data, _ = td.load_task(task, repo, twostep_rule=twostep_rule)
    idc = td.ID_COL[task]
    ids = td.trt_participants(task, data, repo)
    if max_subjects is not None:
        if not 2 <= max_subjects <= len(ids):
            raise ValueError(f"--max-subjects must be between 2 and {len(ids)}")
        rng = np.random.default_rng(subject_seed)
        ids = sorted(rng.choice(ids, size=max_subjects, replace=False).tolist())
    idx = {pid: i + 1 for i, pid in enumerate(ids)}
    data = data[data[idc].isin(ids)].copy()
    if session is not None:
        data = data[data["session"] == session].copy()
    data["J"] = data[idc].map(idx).astype(int)
    if task == "twostep":
        data = data.sort_values(["J", "session", "_row"], kind="stable")
        sd = {"N": int(len(data)), "NS": len(ids), "subj": data["J"].tolist(),
              "c1": data["c1"].tolist(), "c2": data["c2"].tolist(), "st": data["st"].tolist(), "r": data["r"].tolist()}
        if session is None:
            sd["M"] = 2
            sd["session"] = data["session"].astype(int).tolist()
    else:
        data = data.sort_values(["J", "session", "block", "trial"], kind="stable")
        sd = {"N": int(len(data)), "J": data["J"].tolist(), "K": data["K"].astype(int).tolist(),
              "Y": data["Y"].tolist(), "R": data["R"].tolist()}
        if task == "pit":
            sd["V"] = data["V"].tolist()
        if session is None:
            sd["M"] = data["session"].astype(int).tolist()
    return sd, ids, data


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", required=True, choices=list(MODELS))
    ap.add_argument("--session", type=int, choices=[1, 2], default=None, help="Omit for the joint (both-session) model.")
    ap.add_argument("--model", default=None,
                    help="Stem of another single-session Stan file in models/stan/<task>/ (model comparison, Figure S7); "
                         "requires --session. Default: the model reported in the manuscript.")
    ap.add_argument("--repo-root", default=str(REPO))
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--tag", default="")
    ap.add_argument("--chains", type=int, default=4)
    ap.add_argument("--iter-warmup", type=int, default=5000)
    ap.add_argument("--iter-sampling", type=int, default=10000)
    ap.add_argument("--adapt-delta", type=float, default=None, help="Default: 0.95 (two-step), CmdStan default otherwise.")
    ap.add_argument("--max-treedepth", type=int, default=None, help="Default: 12 (two-step), CmdStan default otherwise.")
    ap.add_argument("--seed", type=int, default=20261001)
    ap.add_argument("--max-subjects", type=int, default=None, help="Random participant subset (smoke tests only).")
    ap.add_argument("--subject-seed", type=int, default=20260918)
    ap.add_argument("--save-draws", action="store_true", help="Also save every posterior draw (very large).")
    ap.add_argument("--posterior-sample-size", type=int, default=400,
                    help="Rows of evenly thinned posterior draws to save for parameter recovery (0 = none).")
    ap.add_argument("--twostep-rule", choices=["all", "legacy"], default="all",
                    help="two-step trials: 'all' = every valid trial of both sessions (default); 'legacy' = also drop the first "
                         "9 trials of session 2, as in the original session-2 export")
    ap.add_argument("--check-only", action="store_true", help="Assemble and report the data; do not sample.")
    args = ap.parse_args()

    repo = Path(args.repo_root).resolve()
    spec = MODELS[args.task]
    joint = args.session is None
    if args.model is not None:
        if joint:
            ap.error("--model needs --session 1 or --session 2 (only the model reported in the manuscript has a joint version)")
        stan_file = repo / "models" / "stan" / args.task / f"{args.model}.stan"
        if not stan_file.exists():
            ap.error(f"{stan_file} does not exist")
        stem = f"{args.model}_indep_s{args.session}"
    else:
        stan_file = repo / "models" / "stan" / args.task / (spec["joint"] if joint else spec["single"])
        stem = spec["stem_joint"] if joint else f"{spec['stem_single']}_indep_s{args.session}"
    if args.max_subjects is not None:
        stem += f"_n{args.max_subjects}"
    if args.task == "twostep" and args.twostep_rule == "legacy":
        stem += "_legacytrials"
    if args.tag:
        stem += f"_{args.tag}"
    out_dir = Path(args.out_dir) if args.out_dir else repo / "data" / "parameter_estimates" / args.task
    out_dir.mkdir(parents=True, exist_ok=True)

    stan_data, ids, cleaned = build_stan_data(args.task, args.session, repo, args.max_subjects, args.subject_seed, args.twostep_rule)
    print(f"=== {args.task} {'joint' if joint else f'session {args.session}'}: {stan_file.name} ===")
    print(f"participants={len(ids)}  trials={stan_data['N']}  data_sha256={sha256_json(stan_data)[:16]}")
    if args.check_only:
        return

    adapt_delta = args.adapt_delta if args.adapt_delta is not None else (0.95 if args.task == "twostep" else None)
    max_td = args.max_treedepth if args.max_treedepth is not None else (12 if args.task == "twostep" else None)
    kw = {}
    if adapt_delta is not None:
        kw["adapt_delta"] = adapt_delta
    if max_td is not None:
        kw["max_treedepth"] = max_td

    model = CmdStanModel(stan_file=str(stan_file))
    fit = model.sample(
        data=stan_data,
        chains=args.chains,
        parallel_chains=min(args.chains, 4),
        iter_warmup=args.iter_warmup,
        iter_sampling=args.iter_sampling,
        seed=args.seed,
        show_progress=True,
        **kw,
    )

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    summary = fit.summary(percentiles=(2.5, 50, 97.5), sig_figs=4)
    summary.to_csv(out_dir / f"{stem}_summary_{ts}.tsv", sep="\t")
    pd.DataFrame({"participant_id": ids, "stan_idx": range(1, len(ids) + 1)}).to_csv(
        out_dir / f"{stem}_subjects_{ts}.csv", index=False
    )
    rhat = pd.to_numeric(summary.get("R_hat"), errors="coerce")
    sd = fit.method_variables()
    n_div = int(np.sum(sd["divergent__"])) if "divergent__" in sd else None
    n_td = int(np.sum(sd["treedepth__"] >= (max_td or 10))) if "treedepth__" in sd else None
    diag = fit.diagnose()
    (out_dir / f"{stem}_diagnostics_{ts}.txt").write_text(diag, encoding="utf-8")
    if args.save_draws or args.posterior_sample_size > 0:
        draws = fit.draws_pd()
        if args.posterior_sample_size > 0:
            rows = np.linspace(0, len(draws) - 1, min(args.posterior_sample_size, len(draws))).round().astype(int)
            draws.iloc[rows].to_csv(out_dir / f"{stem}_posterior_sample_{ts}.tsv.gz", sep="\t", index=False, compression="gzip")
        if args.save_draws:
            draws.to_csv(out_dir / f"{stem}_draws_{ts}.tsv.gz", sep="\t", index=False, compression="gzip")
    meta = {
        "task": args.task,
        "session": args.session,
        "stan_file": stan_file.name,
        "stan_file_sha256": sha256_file(stan_file),
        "data_sha256": sha256_json(stan_data),
        "n_participants": len(ids),
        "n_trials": stan_data["N"],
        "chains": args.chains,
        "iter_warmup": args.iter_warmup,
        "iter_sampling": args.iter_sampling,
        "adapt_delta": adapt_delta,
        "max_treedepth": max_td,
        "seed": args.seed,
        "twostep_rule": args.twostep_rule if args.task == "twostep" else None,
        "max_subjects": args.max_subjects,
        "max_rhat": float(rhat.max()),
        "n_divergent": n_div,
        "n_max_treedepth_hits": n_td,
        "cmdstan_version": ".".join(map(str, cmdstan_version())),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "git_commit": git_commit(repo),
        "timestamp": ts,
    }
    (out_dir / f"{stem}_metadata_{ts}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("n_participants", "n_trials", "max_rhat", "n_divergent")}))
    print(f"Wrote {out_dir}/{stem}_*_{ts}.*")


if __name__ == "__main__":
    main()
