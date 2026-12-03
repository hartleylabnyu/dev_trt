#!/usr/bin/env python3
"""Assemble Supplementary Tables S2-S10 from the model outputs, in the layout of the manuscript's tables.

Reads analysis/model_free/*.csv (written by the run_*.R scripts) and writes
analysis/manuscript/tables/S<k>_*.csv plus one markdown file with all tables.

    S2  RISK full model (mean_choice ~ z_age * probability * session * z_exposure + random effects)  risk_full_model_anova.csv
    S3  post hoc: exposure slope by age group within probability                                      risk_exposure_slope_age_contrasts.csv
    S4  RISK probability x session model (Figure 3B)                                                  risk_probability_session_model_anova.csv
    S5  post hoc: session contrasts within probability (Figure 3B model)                              risk_probability_session_posthoc.csv
    S6  PIT Go-response logistic model                                                                pit_action_exposure_logit_type3.csv
    S7  PIT post hoc valence odds ratios (Session 1)                                                  pit_action_exposure_logit_posthoc.csv
    S8  PIT post hoc exposure slopes                                                                  pit_action_exposure_logit_posthoc.csv
    S9  PIT Pavlovian bias score model                                                                pit_pav_bias_session_model_nice.csv
    S10 two-step first-step stay model                                                                twostep_stay_model_manuscript_nice.csv

Usage:  python analysis/manuscript/supplementary_tables.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
MF = REPO / "analysis" / "model_free"
OUT = REPO / "analysis" / "manuscript" / "tables"


def p_fmt(p) -> str:
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return ""
    p = float(p)
    return "<.001" if p < 0.001 else f"{p:.3f}".lstrip("0")


def num(x, nd=2) -> str:
    return "" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{float(x):.{nd}f}"


def anova_f(path: Path, effect_map=None) -> pd.DataFrame:
    d = pd.read_csv(path)
    rows = []
    for r in d.itertuples():
        eff = r.Effect.replace("z_exposure", "exposure_z") if effect_map is None else effect_map(r.Effect)
        rows.append(dict(Effect=eff, df=f"{int(r.df1)}, {r.df2:.2f}", Stat="F", Value=num(r.F), **{"p-value": p_fmt(r.p)}))
    return pd.DataFrame(rows)


def chisq_table(path: Path) -> pd.DataFrame:
    d = pd.read_csv(path)
    d = d[d["Effect"] != "(Intercept)"]
    return pd.DataFrame([dict(Effect=r.Effect, df=int(r.Df), Stat="Chisq", Value=num(r.Chisq), **{"p-value": p_fmt(r._4)}) for r in d.itertuples()])


def nice_table(path: Path, stat: str) -> pd.DataFrame:
    d = pd.read_csv(path)
    rows = []
    for r in d.to_dict("records"):
        val = str(r[stat]).split()[0]
        rows.append(dict(Effect=r["Effect"], df=str(r["df"]), Stat=stat, Value=val, **{"p-value": str(r["p.value"]).replace("<.001", "<.001")}))
    return pd.DataFrame(rows)


def md_table(t: pd.DataFrame) -> str:
    head = "| " + " | ".join(t.columns) + " |\n|" + "|".join("---" for _ in t.columns) + "|\n"
    return head + "".join("| " + " | ".join(str(v) for v in row) + " |\n" for row in t.itertuples(index=False))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    # These tables form one required supplement: a missing model output must not
    # silently produce a shorter supplement alongside stale tables from an older run.
    required = [
        "risk_full_model_anova.csv", "risk_exposure_slopes_by_age_group.csv",
        "risk_exposure_slope_age_contrasts.csv", "risk_probability_session_model_anova.csv",
        "risk_probability_session_posthoc.csv", "pit_action_exposure_logit_type3.csv",
        "pit_action_exposure_logit_posthoc.csv", "pit_pav_bias_session_model_nice.csv",
        "twostep_stay_model_manuscript_nice.csv",
    ]
    for filename in required:
        if not (MF / filename).is_file():
            raise FileNotFoundError(MF / filename)
    tables = {}
    if (MF / "risk_full_model_anova.csv").exists():
        tables["S2_risk_full_model"] = anova_f(MF / "risk_full_model_anova.csv")
    if (MF / "risk_exposure_slope_age_contrasts.csv").exists():
        slopes = pd.read_csv(MF / "risk_exposure_slopes_by_age_group.csv")
        contrasts = pd.read_csv(MF / "risk_exposure_slope_age_contrasts.csv")
        # The exposure slope is linear in standardized age. The three pairwise
        # age-group tests are the same age derivative times three different age
        # separations, hence their identical z statistics. Report that derivative
        # once per probability, plus the actual slopes at each group's mean age.
        # Dividing the saved pairwise estimate AND SE by its z-age separation is
        # the mixed derivative of the fitted mean with respect to age and exposure.
        rows = []
        for probability in (0.2, 0.5, 0.8):
            g = slopes[slopes.probability == probability].set_index("age_group")
            c = contrasts[(contrasts.probability == probability) &
                          (contrasts.contrast_groups == "Children vs Adolescents")].iloc[0]
            delta = float(g.loc["Children", "z_age"] - g.loc["Adolescents", "z_age"])
            estimate, se = float(c.estimate / delta), float(c.SE / abs(delta))
            if not np.isfinite([estimate, se]).all() or se <= 0:
                raise ValueError(f"Invalid S3 age derivative at probability={probability}")
            # An independent pair must imply the same derivative; this catches
            # mismatched contrast labels or a changed/nonlinear age specification.
            other = contrasts[(contrasts.probability == probability) &
                              (contrasts.contrast_groups == "Children vs Adults")].iloc[0]
            delta_other = float(g.loc["Children", "z_age"] - g.loc["Adults", "z_age"])
            np.testing.assert_allclose([estimate, se],
                                       [other.estimate / delta_other, other.SE / abs(delta_other)],
                                       rtol=1e-8, atol=1e-12)
            rows.append(dict(Effect="Change in exposure slope per SD of age", Contrast=f"probability={probability}",
                             Estimate=num(estimate, 4), SE=num(se, 4), df="Inf", Stat="z",
                             Value=num(estimate / se), **{"p-value": p_fmt(c["p.value"])}))
        group_ages = {"Children": "10.9", "Adolescents": "14.8", "Adults": "21.4"}
        for r in slopes.to_dict("records"):
            rows.append(dict(Effect="Exposure slope at the mean age of the group",
                             Contrast=f"probability={r['probability']}; {r['age_group']} (mean age {group_ages[r['age_group']]})",
                             Estimate=num(r["z_exposure.trend"], 3), SE=num(r["SE"], 3), df="Inf", Stat="z",
                             Value=num(r["z.ratio"]), **{"p-value": p_fmt(r["p.value"])}))
        tables["S3_risk_exposure_slope_posthoc"] = pd.DataFrame(rows)
    if (MF / "risk_probability_session_model_anova.csv").exists():
        tables["S4_risk_probability_session_model"] = anova_f(MF / "risk_probability_session_model_anova.csv")
    if (MF / "risk_probability_session_posthoc.csv").exists():
        d = pd.read_csv(MF / "risk_probability_session_posthoc.csv")
        tables["S5_risk_probability_session_posthoc"] = pd.DataFrame([
            dict(Effect=r.contrast, Contrast=f"probability={r.probability}", df=int(round(r.df)), Stat="t", Value=num(r._asdict()["t_ratio"], 3),
                 **{"p-value": p_fmt(r._asdict()["p_value"])})
            for r in d.rename(columns={"t.ratio": "t_ratio", "p.value": "p_value"}).itertuples()
        ])
    if (MF / "pit_action_exposure_logit_type3.csv").exists():
        d = pd.read_csv(MF / "pit_action_exposure_logit_type3.csv").rename(columns={"Pr(>Chisq)": "p"})
        d = d[d["Effect"] != "(Intercept)"]
        tables["S6_pit_go_logistic"] = pd.DataFrame([dict(Effect=r.Effect, df=int(r.Df), Stat="Chisq", Value=num(r.Chisq), **{"p-value": p_fmt(r.p)}) for r in d.itertuples()])
    if (MF / "pit_action_exposure_logit_posthoc.csv").exists():
        ph = pd.read_csv(MF / "pit_action_exposure_logit_posthoc.csv")
        v = ph[ph["test"] == "valence_OR_lose_vs_win"]
        tables["S7_pit_valence_posthoc"] = pd.DataFrame([dict(Effect="valence contrast (lose vs win), Session 1, odds ratio", Contrast=r.level, df="Inf", Stat="OR", Value=num(r.estimate, 3), **{"p-value": p_fmt(r.p)}) for r in v.itertuples()])
        e = ph[ph["test"].isin(["exposure_slope", "exposure_slope_contrast"])]
        tables["S8_pit_exposure_slopes"] = pd.DataFrame([dict(Effect="exposure slope" if r.test == "exposure_slope" else "exposure slope contrast", Contrast=r.level, df="Inf", Estimate=num(r.estimate, 3), SE=num(r.SE, 3), z=num(r.z, 2), **{"p-value": p_fmt(r.p)}) for r in e.itertuples()])
    if (MF / "pit_pav_bias_session_model_nice.csv").exists():
        tables["S9_pit_pavlovian_bias"] = nice_table(MF / "pit_pav_bias_session_model_nice.csv", "F")
    if (MF / "twostep_stay_model_manuscript_nice.csv").exists():
        d = pd.read_csv(MF / "twostep_stay_model_manuscript_nice.csv")
        tables["S10_twostep_stay"] = pd.DataFrame([dict(Effect=r["Effect"], df=r["df"], Stat="Chisq", Value=str(r["Chisq"]).split()[0], **{"p-value": r["p.value"]}) for r in d.to_dict("records")])

    md = ["# Supplementary tables regenerated from the pipeline outputs\n"]
    for name, t in tables.items():
        t.to_csv(OUT / f"{name}.csv", index=False)
        md.append(f"\n## {name}\n\n" + md_table(t) + "\n")
    (OUT / "supplementary_tables.md").write_text("".join(md), encoding="utf-8")
    print("Wrote", ", ".join(tables))


if __name__ == "__main__":
    main()
