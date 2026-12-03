#!/usr/bin/env python3
"""Figure 6: cross-session reliability and age moderation for the three tasks.

Every value is read from the saved reliability tables:
  data/parameter_estimates/<task>/<task>_reliability.csv                    ICC(C,1), bootstrap CI
  data/parameter_estimates/<task>/<task>_attenuation_correction_summary.csv corrected correlation
  data/parameter_estimates/<task>/<task>_attenuation_correction_age_summary.csv  age slope of the corrected correlation
The session-1 x age coefficient (grey, lower panels) is the OLS specification of
analysis/reliability/compute_reliability.py (session 2 ~ session 1 * z-age on joint-fit posterior means);
its p value is checked against age_p_raw of the reliability table. No model is fitted.

Usage: plot_figure6_reliability_age.py <dev_trt repo> <output dir>
"""
import sys, glob
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np, pandas as pd
from scipy import stats

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(REPO/'analysis'/'reliability'))
from compute_reliability import SPEC, session_means
GREY, ORANGE = '#555D64', '#CA6B32'
STEM = 'figure6_reliability_age'
SPECS = [
 ('risk', 'Valence asymmetry', ['b1','q0','a_conf','a_disc'], [r'$\beta$', r'$Q_0$', r'$\eta_{conf}$', r'$\eta_{disconf}$']),
 ('pit', 'Pavlovian bias', ['b1','b3','b4','a1'], [r'$\beta$', r'$\tau_{gain}$', r'$\tau_{loss}$', r'$\eta$']),
 ('twostep', 'Model-based/model-free', ['beta1m','beta1t','alpha1','forget','betac','beta2'],
  [r'$\beta_{MB}$', r'$\beta_{MF}$', r'$\eta$', r'$\phi$', r'$\beta_c$', r'$\beta_2$'])]
JOINT = {'risk': 'rstd_m9_sh_samp10k', 'pit': 'pgng_m3_sh_samp10k', 'twostep': 'twostep_freeforget_samp10k'}


def newest(task, kind):
    f = sorted(glob.glob(str(REPO/'data'/'parameter_estimates'/task/f'{JOINT[task]}_{kind}_*')))
    assert f, (task, kind)
    return f[-1]


def age_coef(x, y, age):
    z = (age - age.mean()) / age.std(ddof=1)
    X = np.column_stack([np.ones(len(x)), x, z, x*z])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ coef; dof = len(y) - 4
    se = np.sqrt((res @ res / dof) * np.linalg.inv(X.T @ X)[3, 3])
    half = stats.t.ppf(.975, dof) * se
    return coef[3], coef[3]-half, coef[3]+half, 2*stats.t.sf(abs(coef[3]/se), dof)


def source_table():
    rows = []
    for task, _, order, _ in SPECS:
        pe = REPO/'data'/'parameter_estimates'/task
        rel = pd.read_csv(pe/f'{task}_reliability.csv').set_index('parameter')
        att = pd.read_csv(pe/f'{task}_attenuation_correction_summary.csv').set_index('param')
        age = pd.read_csv(pe/f'{task}_attenuation_correction_age_summary.csv').set_index('param')
        summ = pd.read_csv(newest(task, 'summary'), sep='\t'); subj = pd.read_csv(newest(task, 'subjects'))
        idc = [c for c in ('subject', 'participant_id') if c in subj.columns][0]
        subj = subj.rename(columns={idc: 'participant'})[['stan_idx', 'participant']]
        ages = pd.read_csv(REPO/'data'/'analysis_ready'/f'age_session1_{task}.csv')
        for p in order:
            r = rel.loc[p]
            rows.append(dict(task=task, parameter=p, metric='ICC_C1', n=int(r.n), estimate=r.icc_c1, lo=r.icc_ci_lo, hi=r.icc_ci_hi, p_value=np.nan))
            a = att.loc[p]; assert not a.flagged
            rows.append(dict(task=task, parameter=p, metric='attenuation_rho', n=int(a.n), estimate=a.rho_median, lo=a.rho_lo, hi=a.rho_hi, p_value=np.nan))
            g = age.loc[p]; assert not g.flagged
            rows.append(dict(task=task, parameter=p, metric='beta_rho_age', n=int(g.n), estimate=g.beta_rho_age_median, lo=g.beta_rho_age_lo, hi=g.beta_rho_age_hi, p_value=np.nan))
            d = session_means(summ, subj, SPEC[task]['params'][p][0], SPEC[task]['bracket']).dropna(subset=['s1', 's2']).merge(ages, on='participant')
            c, lo, hi, pv = age_coef(d.s1.to_numpy(float), d.s2.to_numpy(float), d.age.to_numpy(float))
            np.testing.assert_allclose(pv, r.age_p_raw, rtol=1e-6, atol=1e-8)
            assert len(d) == int(r.age_n)
            rows.append(dict(task=task, parameter=p, metric='session1_x_age', n=len(d), estimate=c, lo=lo, hi=hi, p_value=pv))
    return pd.DataFrame(rows)


def intervals(ax, x, df, color, offset):
    for i, (_, r) in enumerate(df.iterrows()):
        ax.plot([x[i]+offset]*2, [r.lo, r.hi], color=color, lw=1.4, alpha=.85, zorder=2)
        ax.plot([x[i]+offset], [r.estimate], marker='o', ms=5, color=color, zorder=3)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = source_table(); data.to_csv(OUT/f'{STEM}_source_data.csv', index=False)
    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'], 'font.size': 16, 'axes.labelsize': 16,
        'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': .7, 'xtick.labelsize': 15, 'ytick.labelsize': 15,
        'svg.fonttype': 'none', 'pdf.fonttype': 42})
    fig = plt.figure(figsize=(15, 7.8), facecolor='white')
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1], left=.09, right=.91, top=.91, bottom=.22, wspace=.46, hspace=.50)
    for col, (task, title, order, labels) in enumerate(SPECS):
        t = data.loc[data.task == task]; x = np.arange(len(order))
        ax = fig.add_subplot(gs[0, col])
        ax.text(0, 1.17, chr(65+col), transform=ax.transAxes, fontsize=21)
        ax.text(.12, 1.17, title, transform=ax.transAxes, fontsize=20)
        for metric, color, off in [('ICC_C1', GREY, -.11), ('attenuation_rho', ORANGE, .11)]:
            intervals(ax, x, t.loc[t.metric == metric].set_index('parameter').loc[order], color, off)
        ax.set_xlim(-.5, len(order)-.5); ax.set_ylim(0, 1.06); ax.set_yticks([0, .5, 1]); ax.set_ylabel('Reliability' if col == 0 else '')
        ax.set_xticks(x, labels); ax.tick_params(axis='x', length=0, pad=9, labelsize=15)
        for s in ax.spines.values(): s.set_color('#BBC1C5')
        left = fig.add_subplot(gs[1, col]); right = left.twinx()
        for a, metric, color, off, lim, ticks in [(left, 'session1_x_age', GREY, -.11, (-.32, .32), [-.2, 0, .2]),
                                                  (right, 'beta_rho_age', ORANGE, .11, (-1.6, 1.6), [-1, 0, 1])]:
            d = t.loc[t.metric == metric].set_index('parameter').loc[order]
            assert d.lo.min() >= lim[0] and d.hi.max() <= lim[1], (task, metric, d.lo.min(), d.hi.max())
            intervals(a, x, d, color, off); a.set_ylim(*lim); a.set_yticks(ticks); a.tick_params(axis='y', colors=color, length=3)
            for s in a.spines.values(): s.set_color('#BBC1C5')
        right.spines['right'].set_visible(True); left.spines['left'].set_color(GREY); right.spines['right'].set_color(ORANGE); right.spines['left'].set_visible(False)
        left.set_xlim(-.5, len(order)-.5); left.set_xticks(x, labels); left.tick_params(axis='x', length=0, pad=8)
        left.axhline(0, color='#9CA5AB', ls=(0, (3, 3)), lw=.8, zorder=0)
        left.set_title('Age effects', loc='left', fontsize=16, color='#55636B', pad=10)
        if col == 0: left.set_ylabel('Session 1 × age\ncoefficient', color=GREY, labelpad=8)
        if col == 2: right.set_ylabel('Corrected correlation\nage slope (z / SD)', color=ORANGE, labelpad=9)
    fig.legend(handles=[Line2D([], [], color=GREY, marker='o', ls='none', label='ICC(C,1)'),
                        Line2D([], [], color=ORANGE, marker='o', ls='none', label='Attenuation-corrected correlation')],
               loc='lower center', bbox_to_anchor=(.5, .515), ncol=2, frameon=False, fontsize=15, handletextpad=.5, columnspacing=1.6)
    fig.legend(handles=[Line2D([], [], color=GREY, marker='o', ls='none', label='Session 1 × age interaction'),
                        Line2D([], [], color=ORANGE, marker='o', ls='none', label='Age slope of corrected correlation')],
               loc='lower center', bbox_to_anchor=(.5, .09), ncol=2, frameon=False, fontsize=15, handletextpad=.5, columnspacing=1.6)
    for ext in ('png', 'svg', 'pdf'): fig.savefig(OUT/f'{STEM}.{ext}', dpi=300, facecolor='white')
    print(data.round(3).to_string(index=False))


if __name__ == '__main__': main()
