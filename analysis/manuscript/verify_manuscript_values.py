#!/usr/bin/env python3
"""Check saved outputs against the manuscript read on 2026-11-20, without refitting.

Targets below transcribe that dated manuscript, independently of pipeline outputs.
Rounding tolerances reflect printed precision, not a permission to absorb fit changes.
A failure can be a reporting disagreement; this check never rewrites the manuscript.
"""
from __future__ import annotations
import argparse
import math
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
# Each table includes every published row; Inf is an intentional asymptotic df label.
TABLES = {
    2: [
        {'Effect': 'z_age', 'df': '1, 157.82', 'Stat': 'F', 'Value': '2.12', 'p-value': '0.148'},
        {'Effect': 'probability', 'df': '2, 156.95', 'Stat': 'F', 'Value': '450.56', 'p-value': '<.001'},
        {'Effect': 'session', 'df': '1, 157.03', 'Stat': 'F', 'Value': '1.05', 'p-value': '0.306'},
        {'Effect': 'exposure_z', 'df': '1, 156.98', 'Stat': 'F', 'Value': '18.68', 'p-value': '<.001'},
        {'Effect': 'z_age:probability', 'df': '2, 159.26', 'Stat': 'F', 'Value': '1.4', 'p-value': '0.249'},
        {'Effect': 'z_age:session', 'df': '1, 157.05', 'Stat': 'F', 'Value': '4.04', 'p-value': '0.046'},
        {'Effect': 'probability:session', 'df': '2, 14151.04', 'Stat': 'F', 'Value': '37.07', 'p-value': '<.001'},
        {'Effect': 'z_age:exposure_z', 'df': '1, 158.07', 'Stat': 'F', 'Value': '3.62', 'p-value': '0.059'},
        {'Effect': 'probability:exposure_z', 'df': '2, 156.98', 'Stat': 'F', 'Value': '289.24', 'p-value': '<.001'},
        {'Effect': 'session:exposure_z', 'df': '1, 14145.07', 'Stat': 'F', 'Value': '4.22', 'p-value': '0.04'},
        {'Effect': 'z_age:probability:session', 'df': '2, 14152.49', 'Stat': 'F', 'Value': '2.3', 'p-value': '0.101'},
        {'Effect': 'z_age:probability:exposure_z', 'df': '2, 158.05', 'Stat': 'F', 'Value': '4.24', 'p-value': '0.016'},
        {'Effect': 'z_age:session:exposure_z', 'df': '1, 14148.13', 'Stat': 'F', 'Value': '3.05', 'p-value': '0.081'},
        {'Effect': 'probability:session:exposure_z', 'df': '2, 14142.23', 'Stat': 'F', 'Value': '0.45', 'p-value': '0.64'},
        {'Effect': 'z_age:probability:session:exposure_z', 'df': '2, 14154.51', 'Stat': 'F', 'Value': '1.7', 'p-value': '0.182'},
    ],
    3: [
        {'Effect': 'Change in exposure slope per SD of age', 'Contrast': 'probability=0.2', 'Estimate': '-0.0001', 'SE': '0.0042', 'df': 'Inf', 'Stat': 'z', 'Value': '-0.04', 'p-value': '0.972'},
        {'Effect': 'Change in exposure slope per SD of age', 'Contrast': 'probability=0.5', 'Estimate': '0.0059', 'SE': '0.0051', 'df': 'Inf', 'Stat': 'z', 'Value': '1.16', 'p-value': '0.246'},
        {'Effect': 'Change in exposure slope per SD of age', 'Contrast': 'probability=0.8', 'Estimate': '0.0151', 'SE': '0.0047', 'df': 'Inf', 'Stat': 'z', 'Value': '3.21', 'p-value': '0.001'},
        {'Effect': 'Exposure slope at the mean age of the group', 'Contrast': 'probability=0.2; Children (mean age 10.9)', 'Estimate': '-0.084', 'SE': '0.007', 'df': 'Inf', 'Stat': 'z', 'Value': '-12.01', 'p-value': '<.001'},
        {'Effect': 'Exposure slope at the mean age of the group', 'Contrast': 'probability=0.2; Adolescents (mean age 14.8)', 'Estimate': '-0.084', 'SE': '0.005', 'df': 'Inf', 'Stat': 'z', 'Value': '-17.82', 'p-value': '<.001'},
        {'Effect': 'Exposure slope at the mean age of the group', 'Contrast': 'probability=0.2; Adults (mean age 21.4)', 'Estimate': '-0.084', 'SE': '0.006', 'df': 'Inf', 'Stat': 'z', 'Value': '-14.65', 'p-value': '<.001'},
        {'Effect': 'Exposure slope at the mean age of the group', 'Contrast': 'probability=0.5; Children (mean age 10.9)', 'Estimate': '-0.018', 'SE': '0.008', 'df': 'Inf', 'Stat': 'z', 'Value': '-2.12', 'p-value': '0.034'},
        {'Effect': 'Exposure slope at the mean age of the group', 'Contrast': 'probability=0.5; Adolescents (mean age 14.8)', 'Estimate': '-0.013', 'SE': '0.006', 'df': 'Inf', 'Stat': 'z', 'Value': '-2.29', 'p-value': '0.022'},
        {'Effect': 'Exposure slope at the mean age of the group', 'Contrast': 'probability=0.5; Adults (mean age 21.4)', 'Estimate': '-0.005', 'SE': '0.007', 'df': 'Inf', 'Stat': 'z', 'Value': '-0.65', 'p-value': '0.513'},
        {'Effect': 'Exposure slope at the mean age of the group', 'Contrast': 'probability=0.8; Children (mean age 10.9)', 'Estimate': '0.027', 'SE': '0.008', 'df': 'Inf', 'Stat': 'z', 'Value': '3.48', 'p-value': '<.001'},
        {'Effect': 'Exposure slope at the mean age of the group', 'Contrast': 'probability=0.8; Adolescents (mean age 14.8)', 'Estimate': '0.04', 'SE': '0.005', 'df': 'Inf', 'Stat': 'z', 'Value': '7.49', 'p-value': '<.001'},
        {'Effect': 'Exposure slope at the mean age of the group', 'Contrast': 'probability=0.8; Adults (mean age 21.4)', 'Estimate': '0.061', 'SE': '0.006', 'df': 'Inf', 'Stat': 'z', 'Value': '9.51', 'p-value': '<.001'},
    ],
    4: [
        {'Effect': 'z_age', 'df': '1, 157.47', 'Stat': 'F', 'Value': '2.28', 'p-value': '0.133'},
        {'Effect': 'probability', 'df': '2, 785.00', 'Stat': 'F', 'Value': '1086.38', 'p-value': '<.001'},
        {'Effect': 'session', 'df': '1, 785.13', 'Stat': 'F', 'Value': '0.70', 'p-value': '0.405'},
        {'Effect': 'z_age:probability', 'df': '2, 785.00', 'Stat': 'F', 'Value': '4.18', 'p-value': '0.016'},
        {'Effect': 'z_age:session', 'df': '1, 785.39', 'Stat': 'F', 'Value': '2.84', 'p-value': '0.092'},
        {'Effect': 'probability:session', 'df': '2, 785.00', 'Stat': 'F', 'Value': '4.25', 'p-value': '0.015'},
        {'Effect': 'z_age:probability:session', 'df': '2, 785.00', 'Stat': 'F', 'Value': '0.24', 'p-value': '0.784'},
    ],
    5: [
        {'Effect': 'session_1 - session_2', 'Contrast': 'probability=0.2', 'df': '785', 'Stat': 't', 'Value': '2.696', 'p-value': '0.007'},
        {'Effect': 'session_1 - session_2', 'Contrast': 'probability=0.5', 'df': '785', 'Stat': 't', 'Value': '0.134', 'p-value': '0.894'},
        {'Effect': 'session_1 - session_2', 'Contrast': 'probability=0.8', 'df': '785', 'Stat': 't', 'Value': '-1.385', 'p-value': '0.166'},
    ],
    6: [
        {'Effect': 'valence', 'df': '1', 'Stat': 'Chisq', 'Value': '707.12', 'p-value': '<.001'},
        {'Effect': 'action', 'df': '1', 'Stat': 'Chisq', 'Value': '3090.46', 'p-value': '<.001'},
        {'Effect': 'z_exposure', 'df': '1', 'Stat': 'Chisq', 'Value': '45.79', 'p-value': '<.001'},
        {'Effect': 'z_age', 'df': '1', 'Stat': 'Chisq', 'Value': '0.03', 'p-value': '0.865'},
        {'Effect': 'session', 'df': '1', 'Stat': 'Chisq', 'Value': '53.14', 'p-value': '<.001'},
        {'Effect': 'valence:action', 'df': '1', 'Stat': 'Chisq', 'Value': '9.05', 'p-value': '0.003'},
        {'Effect': 'valence:z_exposure', 'df': '1', 'Stat': 'Chisq', 'Value': '10.93', 'p-value': '<.001'},
        {'Effect': 'action:z_exposure', 'df': '1', 'Stat': 'Chisq', 'Value': '1534.68', 'p-value': '<.001'},
        {'Effect': 'valence:z_age', 'df': '1', 'Stat': 'Chisq', 'Value': '22.25', 'p-value': '<.001'},
        {'Effect': 'action:z_age', 'df': '1', 'Stat': 'Chisq', 'Value': '309.67', 'p-value': '<.001'},
        {'Effect': 'z_exposure:z_age', 'df': '1', 'Stat': 'Chisq', 'Value': '3.91', 'p-value': '0.048'},
        {'Effect': 'valence:session', 'df': '1', 'Stat': 'Chisq', 'Value': '71.13', 'p-value': '<.001'},
        {'Effect': 'action:session', 'df': '1', 'Stat': 'Chisq', 'Value': '0.56', 'p-value': '0.454'},
        {'Effect': 'z_exposure:session', 'df': '1', 'Stat': 'Chisq', 'Value': '9.07', 'p-value': '0.003'},
        {'Effect': 'z_age:session', 'df': '1', 'Stat': 'Chisq', 'Value': '1.11', 'p-value': '0.293'},
        {'Effect': 'valence:action:z_exposure', 'df': '1', 'Stat': 'Chisq', 'Value': '1.05', 'p-value': '0.305'},
        {'Effect': 'valence:action:z_age', 'df': '1', 'Stat': 'Chisq', 'Value': '0.92', 'p-value': '0.337'},
        {'Effect': 'valence:z_exposure:z_age', 'df': '1', 'Stat': 'Chisq', 'Value': '0.09', 'p-value': '0.769'},
        {'Effect': 'action:z_exposure:z_age', 'df': '1', 'Stat': 'Chisq', 'Value': '59.12', 'p-value': '<.001'},
        {'Effect': 'valence:action:session', 'df': '1', 'Stat': 'Chisq', 'Value': '14.89', 'p-value': '<.001'},
        {'Effect': 'valence:z_exposure:session', 'df': '1', 'Stat': 'Chisq', 'Value': '0.48', 'p-value': '0.489'},
        {'Effect': 'action:z_exposure:session', 'df': '1', 'Stat': 'Chisq', 'Value': '1.44', 'p-value': '0.230'},
        {'Effect': 'valence:z_age:session', 'df': '1', 'Stat': 'Chisq', 'Value': '0.56', 'p-value': '0.453'},
        {'Effect': 'action:z_age:session', 'df': '1', 'Stat': 'Chisq', 'Value': '0.18', 'p-value': '0.669'},
        {'Effect': 'z_exposure:z_age:session', 'df': '1', 'Stat': 'Chisq', 'Value': '0.05', 'p-value': '0.821'},
        {'Effect': 'valence:action:z_exposure:z_age', 'df': '1', 'Stat': 'Chisq', 'Value': '2.04', 'p-value': '0.153'},
        {'Effect': 'valence:action:z_exposure:session', 'df': '1', 'Stat': 'Chisq', 'Value': '2.06', 'p-value': '0.151'},
        {'Effect': 'valence:action:z_age:session', 'df': '1', 'Stat': 'Chisq', 'Value': '3.55', 'p-value': '0.059'},
        {'Effect': 'valence:z_exposure:z_age:session', 'df': '1', 'Stat': 'Chisq', 'Value': '1.87', 'p-value': '0.172'},
        {'Effect': 'action:z_exposure:z_age:session', 'df': '1', 'Stat': 'Chisq', 'Value': '1.18', 'p-value': '0.277'},
        {'Effect': 'valence:action:z_exposure:z_age:session', 'df': '1', 'Stat': 'Chisq', 'Value': '0.94', 'p-value': '0.333'},
    ],
    7: [
        {'Effect': 'valence contrast (lose vs win), Session 1, odds ratio', 'Contrast': 'action=no-go', 'df': 'Inf', 'Stat': 'OR', 'Value': '0.359', 'p-value': '<.001'},
        {'Effect': 'valence contrast (lose vs win), Session 1, odds ratio', 'Contrast': 'action=go', 'df': 'Inf', 'Stat': 'OR', 'Value': '0.244', 'p-value': '<.001'},
    ],
    8: [
        {'Effect': 'exposure slope', 'Contrast': 'action=no-go', 'df': 'Inf', 'Estimate': '-0.506', 'SE': '0.019', 'z': '-27.14', 'p-value': '<.001'},
        {'Effect': 'exposure slope', 'Contrast': 'action=go', 'df': 'Inf', 'Estimate': '0.279', 'SE': '0.020', 'z': '13.69', 'p-value': '<.001'},
        {'Effect': 'exposure slope contrast', 'Contrast': '(no-go) - go', 'df': 'Inf', 'Estimate': '-0.784', 'SE': '0.020', 'z': '-39.17', 'p-value': '<.001'},
    ],
    9: [
        {'Effect': 'z_age', 'df': '1, 149.54', 'Stat': 'F', 'Value': '2.88', 'p-value': '0.092'},
        {'Effect': 'session', 'df': '1, 149.01', 'Stat': 'F', 'Value': '12.13', 'p-value': '<.001'},
        {'Effect': 'z_age:session', 'df': '1, 149.02', 'Stat': 'F', 'Value': '0', 'p-value': '0.995'},
    ],
    10: [
        {'Effect': 'previous_reward', 'df': '1', 'Stat': 'Chisq', 'Value': '106.67', 'p-value': '<.001'},
        {'Effect': 'previous_transition', 'df': '1', 'Stat': 'Chisq', 'Value': '14.11', 'p-value': '<.001'},
        {'Effect': 'age_z', 'df': '1', 'Stat': 'Chisq', 'Value': '0.05', 'p-value': '0.825'},
        {'Effect': 'session', 'df': '1', 'Stat': 'Chisq', 'Value': '52.14', 'p-value': '<.001'},
        {'Effect': 'previous_reward:previous_transition', 'df': '1', 'Stat': 'Chisq', 'Value': '81.27', 'p-value': '<.001'},
        {'Effect': 'previous_reward:age_z', 'df': '1', 'Stat': 'Chisq', 'Value': '8.11', 'p-value': '0.004'},
        {'Effect': 'previous_transition:age_z', 'df': '1', 'Stat': 'Chisq', 'Value': '12.02', 'p-value': '<.001'},
        {'Effect': 'previous_reward:session', 'df': '1', 'Stat': 'Chisq', 'Value': '1.99', 'p-value': '0.158'},
        {'Effect': 'previous_transition:session', 'df': '1', 'Stat': 'Chisq', 'Value': '0.75', 'p-value': '0.387'},
        {'Effect': 'age_z:session', 'df': '1', 'Stat': 'Chisq', 'Value': '11.92', 'p-value': '<.001'},
        {'Effect': 'previous_reward:previous_transition:age_z', 'df': '1', 'Stat': 'Chisq', 'Value': '6.2', 'p-value': '0.013'},
        {'Effect': 'previous_reward:previous_transition:session', 'df': '1', 'Stat': 'Chisq', 'Value': '0.97', 'p-value': '0.325'},
        {'Effect': 'previous_reward:age_z:session', 'df': '1', 'Stat': 'Chisq', 'Value': '2.83', 'p-value': '0.092'},
        {'Effect': 'previous_transition:age_z:session', 'df': '1', 'Stat': 'Chisq', 'Value': '0.37', 'p-value': '0.546'},
        {'Effect': 'previous_reward:previous_transition:age_z:session', 'df': '1', 'Stat': 'Chisq', 'Value': '1.07', 'p-value': '0.301'},
    ],
}
# Parameter order agrees with Figure 6. Entries are ICC, corrected rho, age slope
# (estimate, lower, upper). Risk text reports only age interval endpoints.
PARAMS = {
 'risk': {'b1': ((.77,.70,.83),(.72,.59,.82),(None,-.04,.45)), 'q0': ((.83,.77,.88),(.78,.65,.87),(None,-.23,.43)),
          'a_conf': ((.85,.79,.89),(.81,.52,.98),(None,-.80,.80)), 'a_disc': ((.75,.68,.82),(.67,.45,.84),(None,-.91,.19))},
 'pit': {'b1': ((.82,.74,.88),(.76,.54,.92),(-.55,-1.27,-.07)), 'b3': ((.76,.65,.83),(.71,.59,.79),(-.22,-.39,-.05)),
         'b4': ((.72,.54,.83),(.66,.55,.76),(-.17,-.34,.00)), 'a1': ((.91,.86,.94),(.80,.24,.99),(.00,-1.12,1.23))},
 'twostep': {'beta1m': ((.93,.90,.96),(.98,.88,.99),(-.33,-1.42,1.03)), 'beta1t': ((.65,.50,.77),(.89,.56,.99),(-.12,-1.28,1.01)),
             'alpha1': ((.89,.85,.93),(.76,.66,.84),(.08,-.12,.30)), 'forget': ((.74,.64,.82),(.71,.49,.88),(.14,-.30,.72)),
             'betac': ((.75,.65,.82),(.74,.61,.85),(.08,-.20,.39)), 'beta2': ((.88,.80,.91),(.82,.54,.98),(-.04,-1.09,.96))}}
N = {'risk':159, 'pit':151, 'twostep':141}

class ValueChecker:
    def __init__(self, repo): self.repo, self.rows = repo, []
    def add(self, name, expected, actual, tol=0):
        finite = math.isfinite(float(actual))
        ok = finite and math.isfinite(float(expected)) and abs(float(actual)-float(expected)) <= tol + 1e-12
        self.rows.append(dict(check=name, manuscript=expected, observed=actual, tolerance=tol, passed=ok))
    def require(self, name, ok): self.add(name, 1, int(bool(ok)))
    def read(self, path, **kw):
        d = pd.read_csv(self.repo/path, **kw)
        if d.empty: raise ValueError(f'empty required input: {path}')
        return d
    def section(self, name, fn):
        try: fn()
        except (OSError, ValueError, KeyError, IndexError, AssertionError) as e:
            self.rows.append(dict(check=name+' required input/schema', manuscript='present and valid', observed=str(e), tolerance=0, passed=False))
    def parameters(self, task):
        base = f'data/parameter_estimates/{task}/{task}'
        cols = [('icc_c1','icc_ci_lo','icc_ci_hi'),('rho_median','rho_lo','rho_hi'),('beta_rho_age_median','beta_rho_age_lo','beta_rho_age_hi')]
        for kind, suffix, index, cs in zip(range(3), ('_reliability.csv','_attenuation_correction_summary.csv','_attenuation_correction_age_summary.csv'), ('parameter','param','param'), cols):
            d = self.read(base+suffix).set_index(index)
            self.require(f'{task} {suffix} parameter identity', d.index.is_unique and set(d.index)==set(PARAMS[task]))
            for p, truth in PARAMS[task].items():
                self.add(f'{task} {p} {kind} N', N[task], d.loc[p,'n'])
                self.require(f'{task} {p} {kind} finite', np.isfinite(d.loc[p,list(cs)].to_numpy(float)).all())
                if kind: self.require(f'{task} {p} {kind} not flagged', str(d.loc[p,'flagged']).lower()=='false')
                for col, val in zip(cs,truth[kind]):
                    if val is not None:
                        if task=='twostep' and col=='rho_hi' and p in ('beta1m','beta1t'):
                            self.require(f'{task} {p} rho_hi > .99', d.loc[p,col]>.99)
                        else: self.add(f'{task} {p} {col}',val,d.loc[p,col],.005)
        rel = self.read(base+'_reliability.csv').set_index('parameter')
        for field, floor in [('age_p_rank',{'risk':.24,'twostep':.20}), ('age_p_raw',{'risk':.40,'twostep':.18})]:
            if task in floor:
                # The prose minima are rounded to two decimal places.
                self.require(f'{task} all {field} >= {floor[task]:.2f} (rounded)', np.isfinite(rel[field]).all() and rel[field].min()>=floor[task]-.005)
        if task=='pit':
            for p, a, b in [('b1',.81,.99),('b3',.05,.23),('b4',.29,.037),('a1',.15,.36)]:
                self.add(f'pit {p} age p rank',a,rel.loc[p,'age_p_rank'],.005)
                self.add(f'pit {p} age p raw',b,rel.loc[p,'age_p_raw'],.0005 if p=='b4' else .005)
    def tables(self, k):
        for k, rows in [(k,TABLES[k])]:
            paths=list((self.repo/'analysis/manuscript/tables').glob(f'S{k}_*.csv'))
            if len(paths)!=1: raise ValueError(f'S{k}: expected exactly one table, found {paths}')
            d=pd.read_csv(paths[0],dtype=str,keep_default_na=False)
            self.require(f'S{k} row count',len(d)==len(rows))
            for i, row in enumerate(rows):
                for col, expected in row.items():
                    observed=d.iloc[i][col]; key=f'S{k} row {i+1} {col}'
                    if col in ('Effect','Contrast','Stat') or expected=='Inf':
                        self.require(key, observed.replace(';',',')==expected.replace(';',','))
                    elif col=='df':
                        exp=[float(x) for x in expected.split(',')]; obs=[float(x) for x in observed.split(',')]
                        self.require(key+' dimensions',len(exp)==len(obs))
                        for j,(x,y) in enumerate(zip(exp,obs)): self.add(key+f' [{j}]',x,y,.005 if '.' in expected else 0)
                    elif expected.startswith('<'):
                        actual=float(observed.lstrip('<'))
                        self.require(key,np.isfinite(actual) and 0<=actual and
                                     (actual<=float(expected[1:]) if observed.startswith('<') else actual<float(expected[1:])))
                    elif observed.startswith('<'):
                        # A bound cannot establish agreement with a manuscript point value.
                        # Record the disagreement and continue checking subsequent rows.
                        self.require(key, False)
                    else:
                        decimals=max(3 if col=='p-value' else 2,len(expected.split('.')[1]) if '.' in expected else 0)
                        self.add(key,float(expected),float(observed),.5*10**(-decimals))
    def samples(self):
        tb='analysis/manuscript/tables/'
        d=self.read(tb+'sample_description.csv').set_index('age_group')
        for group,n,m,sd in [('Children (10-12)',42,10.86,.81),('Adolescents (13-17)',58,14.76,1.34),('Adults (18-25)',83,21.36,2.29)]:
            for field,val,tol in [('n',n,0),('age_mean',m,.05),('age_sd',sd,.005)]: self.add(group+' '+field,val,d.loc[group,field],tol)
        dm=self.read(tb+'demographics_summary.csv')
        for group,values in [('Children (10-12)',(15,26,1)),('Adolescents (13-17)',(26,28,4)),('Adults (18-25)',(60,21,2))]:
            for cat,val in zip(('Female','Male','Other'),values):
                r=dm[(dm.section=='gender')&(dm.group==group)&(dm.category==cat)]
                self.require(group+' '+cat+' identity',len(r)==1); self.add(group+' '+cat,val,r.iloc[0]['n'])
        for section,cat,val in [('race','Caucasian/White',44.8),('race','Asian',33.3),('race','Mixed Race',12.0),('race','Black/African American',9.3),('race','Pacific Islander/Native Hawaiian',.5),('hispanic','Y',10.4)]:
            r=dm[(dm.section==section)&(dm.group=='all')&(dm.category==cat)]
            self.require(cat+' identity',len(r)==1); self.add(cat+' %',val,r.iloc[0]['percent'],.05)
        s=self.read(tb+'table_S1_retest_interval.csv').set_index('task')
        for task,m,sd in [('Valence asymmetry task',18.4,3.59),('Pavlovian bias task',18.4,4.01),('Model-based/model-free task',17.6,2.63)]:
            self.add('S1 '+task+' mean',m,s.loc[task,'mean'],.05); self.add('S1 '+task+' sd',sd,s.loc[task,'sd'],.005)
        self.add('overall mean of task means',18.15,s['mean'].mean(),.005)
        flow=self.read(tb+'sample_flow.csv').set_index('task')
        for task,n in N.items(): self.add(task+' analysed N',n,flow.loc[task,'analysed_reliability_and_models'])
        self.add('risk exclusions',2,flow.loc['risk','left_out_of_all_analyses'])
        self.add('two-step exclusions',0,flow.loc['twostep','left_out_of_all_analyses'])
        self.add('PIT four excluded: retest pool minus analysed',4,flow.loc['pit','retest_pool']-flow.loc['pit','analysed_reliability_and_models'])
    def recovery(self):
        for task,values in [('risk',(.85,.78,.91)),('pit',(.92,.89,.94)),('twostep',(.89,.84,.96))]:
            d=self.read(f'analysis/model_checks/results/recovery_{task}_summary.csv').set_index('parameter')
            self.require(task+' recovery exact parameter set',d.index.is_unique and set(d.index)==set(PARAMS[task]))
            self.require(task+' recovery pooled row N',(d.n==(500 if task=='risk' else 1000)).all())
            r=d.pearson_r.to_numpy(float); self.require(task+' finite recovery',np.isfinite(r).all())
            for label,val,obs in zip(('mean','minimum','maximum'),values,(r.mean(),r.min(),r.max())):
                self.add(task+' recovery '+label,val,obs,.005)
        d=self.read('analysis/model_checks/results/ppc_summary.csv')
        for task,n in N.items():
            sub=d[d.task==task]; self.require(task+' PPC both sessions',set(sub.session)=={1,2})
            self.require(task+' PPC finite N',np.isfinite(sub[['n_points','n_participants']].to_numpy(float)).all())
            self.require(task+' PPC participant N',(sub.n_participants==n).all())
            b=sub[sub.panel.str.startswith('B')]
            self.require(task+' PPC B row set',len(b)==(4 if task=='twostep' else 2))
            self.require(task+' PPC B finite',np.isfinite(b[['spearman_rho','rmse']].to_numpy(float)).all())
            if task=='pit': self.require('PIT PPC 604 points',(b.n_points==604).all())
    def model_comparison(self):
        actual=self.read('outputs/figures/figureS7_model_comparison.csv')
        reference=self.read('analysis/model_comparison/reference_figureS7_model_comparison.csv')
        self.require('S7 18 rows and expected families',actual.groupby('task').size().to_dict()=={'RISK':7,'PIT':6,'Two-step':5})
        self.require('S7 unique task/model identities',not actual.duplicated(['task','model']).any())
        self.require('S7 numeric finite',np.isfinite(actual.select_dtypes(include='number').to_numpy()).all())
        self.require('S7 exact saved comparison',actual.equals(reference))
    def descriptives(self):
        import sys
        sys.path.insert(0,str(self.repo/'analysis/data_prep'))
        from trial_data import load_task, trt_participants
        self.read('data/exclusions/trt_excluded_participants.csv')
        r=pd.concat([self.read(f'data/behavioral/risk/s{s}/data.csv',low_memory=False).assign(session=s) for s in (1,2)])
        r=r[r.subject.isin(trt_participants('risk',r,self.repo))].dropna(subset=['exposure','choice','probability'])
        means=r.groupby(['subject','session','probability']).choice.mean().groupby(['session','probability']).mean()
        for sess,vals in [(1,(.279,.539,.777)),(2,(.235,.536,.800))]:
            for pr,val in zip((.2,.5,.8),vals): self.add(f'risk session {sess} p{pr} risky proportion',val,means.loc[sess,pr],.0005)
        # The narrative follows Session 1; keep the contrast on the probability scale.
        by_person=r[r.session==1].groupby(['subject','probability']).choice.mean().unstack()
        diff=by_person[.8]-by_person[.2]; m=diff.mean(); half=1.96*diff.std(ddof=1)/np.sqrt(len(diff))
        for label,val,obs in [('mean',.50,m),('CI low',.46,m-half),('CI high',.54,m+half),('SD',.26,diff.std(ddof=1)),('5th percentile',.02,diff.quantile(.05)),('95th percentile',.83,diff.quantile(.95))]:
            self.add('Risk Session1 .8-minus-.2 '+label,val,obs,.005)
        d=self.read('analysis/model_free/risk_session_contrasts_by_probability.csv').set_index('probability')
        for pr,t,pv in [(.2,4.84,.001),(.5,.24,.810),(.8,2.49,.013)]:
            self.add(f'Risk S2 session contrast p={pr} abs(t)',t,abs(d.loc[pr,'t.ratio']),.005)
            self.add(f'Risk S2 session contrast p={pr} df',275,d.loc[pr,'df'],.5)
            if pr==.2: self.require('Risk .2 session contrast p<.001',0<=d.loc[pr,'p.value']<pv)
            else: self.add(f'Risk S2 session contrast p={pr} p',pv,d.loc[pr,'p.value'],.0005)
        d=self.read('analysis/model_free/risk_session_contrasts_by_age_group.csv').set_index('age_group')
        for group,t,pv in [('10-15',2.16,.032),('15-20',1.04,.298),('20-25',.84,.401)]:
            self.add('Risk age '+group+' abs(t)',t,abs(d.loc[group,'t.ratio']),.005)
            self.add('Risk age '+group+' p',pv,d.loc[group,'p.value'],.0005)
        d=self.read('analysis/model_free/risk_marginal_means_session_by_age_group.csv')
        for sess,val in [('session_1',.553),('session_2',.528)]:
            self.add('Risk youngest '+sess+' mean',val,d[(d.age_group=='10-15')&(d.session==sess)].iloc[0].emmean,.0005)
        p,_=load_task('pit',repo=self.repo); p=p[p.subject.isin(trt_participants('pit',p,self.repo))]; p=p[p.session==1]
        self.require('PIT Session1 expected trial types',set(zip(p.valence,p.action))=={('win','go'),('lose','go'),('win','no-go'),('lose','no-go')})
        # Common study baseline age: first risk-session age, with
        # concordant other-task Session-1 ages for the two absent risk records.
        baseline=self.read('data/analysis_ready/age_study_baseline.csv').set_index('participant')
        self.require('common baseline unique participant ages',baseline.index.is_unique)
        p=p.assign(age=p.subject.map(baseline.age))
        p=p.assign(age_band=pd.cut(p.age,bins=[10,15,20,26],labels=['10<=age<15','15<=age<20','20<=age<26'],right=False))
        self.require('PIT age bands cover all Session1 trials',p.age_band.notna().all())
        age_means=p.groupby(['age_band','action'],observed=True).choice.mean()
        for band,go,nogo in [('10<=age<15',.746,.399),('15<=age<20',.822,.356),('20<=age<26',.806,.352)]:
            for action,val in [('go',go),('no-go',nogo)]: self.add('PIT '+band+' '+action+' Go proportion',val,age_means.loc[band,action],.005)
        means=p.groupby(['valence','action']).choice.mean()
        for key,val in [(('win','go'),.89),(('lose','go'),.69),(('win','no-go'),.48),(('lose','no-go'),.26)]: self.add('PIT Go proportion '+str(key),val,means.loc[key],.005)

def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        a=ValueChecker(Path(tmp))
        a.section('removed required CSV',lambda:a.read('required.csv'))
        assert len(a.rows)==1 and not a.rows[0]['passed']
        a.add('altered value',.77,.20,.005); assert not a.rows[-1]['passed']
        a.add('NaN cannot pass',.77,float('nan'),.005); assert not a.rows[-1]['passed']
        a.add('rounded agreement',.77,.7708,.005); assert a.rows[-1]['passed']
    print('Negative checks: missing required file, altered value and NaN rejected.')

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--repo',type=Path,default=REPO); ap.add_argument('--self-test',action='store_true'); args=ap.parse_args()
    if args.self_test: self_test(); return 0
    a=ValueChecker(args.repo)
    for task in PARAMS: a.section(task+' reliability',lambda t=task:a.parameters(t))
    for k in TABLES: a.section(f'S{k}',lambda k=k:a.tables(k))
    for name,fn in [('sample and S1',a.samples),('recovery and PPC',a.recovery),('trial descriptives',a.descriptives),('S7',a.model_comparison)]: a.section(name,fn)
    out=pd.DataFrame(a.rows); dest=args.repo/'outputs'; dest.mkdir(exist_ok=True)
    out.to_csv(dest/'manuscript_value_checks.csv',index=False)
    bad=out[~out.passed]; summary=f'Cached manuscript checks: {len(out)-len(bad)}/{len(out)} pass; {len(bad)} disagreements/errors. No model refits.\n'
    text=summary+bad.to_string(index=False)+'\nLimit: priors, complete fit diagnostics, artwork, unreported descriptive derivations and statistical interpretation require a separate review.\n'
    (dest/'manuscript_value_checks.txt').write_text(text); print(text)
    return int(len(bad)>0)

if __name__=='__main__': raise SystemExit(main())
