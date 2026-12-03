"""The three behavioral models of the manuscript as plain functions: replay observed trials (posterior predictive checks)
or generate new choices (parameter recovery).

Each function follows the likelihood of the Stan model line by line (models/stan/):

    RISK     rstd_m9_sh.stan / rstd_m9.stan                    confirmatory / disconfirmatory learning of a risky card's value
    PIT      pgng_m3_sh.stan / pgng_m3.stan                    Q-learning with a valence-specific go bias
    two-step two_step_free_forgetting_nc.stan                  model-based / model-free hybrid with forgetting and stickiness

"Replay" feeds the observed choices and outcomes through the model and returns the model's probability of each observed
trial's choice-1 response BEFORE it was made (one-step-ahead predictive probabilities); "simulate" samples the choices
from those probabilities and, where the outcome depends on the choice, generates the outcomes from the task's rules.
"""

from __future__ import annotations

import numpy as np
from scipy.special import expit
from scipy.stats import norm

# ----------------------------------------------------------------------------------------------------------- RISK


def risk_run(K, R, params, Y=None, rng=None):
    """One participant x session of the valence asymmetry task.

    K: deck (1..15) per trial; R: outcome of the risky option per trial (1 = +10, 0 = 0), shown on every trial;
    params = (b1, q0, a_conf, a_disc). With ``Y`` the observed choices are replayed, otherwise they are drawn with ``rng``.
    Returns (p_risky, Y)."""
    b1, q0, a_conf, a_disc = params
    Q = {}
    n = len(K)
    p = np.empty(n)
    y = np.empty(n, dtype=int) if Y is None else np.asarray(Y, dtype=int)
    for i in range(n):
        k = K[i]
        q = Q.get(k, q0)
        p[i] = expit(b1 * (q - 0.5))
        if Y is None:
            y[i] = int(rng.random() < p[i])
        delta = R[i] - q
        if delta == 0:
            eta = 0.0
        else:
            confirm = (y[i] == 1 and delta > 0) or (y[i] == 0 and delta < 0)
            eta = a_conf if confirm else a_disc
        Q[k] = q + eta * delta
    return p, y


# ------------------------------------------------------------------------------------------------------------ PIT


def pit_run(K, V, params, R=None, Y=None, required_go=None, rng=None, p_veridical=0.8):
    """One participant x session of the Pavlovian bias task.

    K: stimulus index per trial; V: 1 = win cue, 0 = loss cue; params = (beta, tau_gain, tau_loss, eta).
    Replay: pass the observed Y (go = 1) and R (1 = the better outcome). Simulation: pass ``required_go`` (1 where the
    correct response is go) and ``rng``; the response is drawn from the model and the better outcome is delivered with
    probability ``p_veridical`` (0.8) after a correct and 1 - ``p_veridical`` after an incorrect response, as in the
    task (jspsych sham = Math.random() < 0.2 reverses the feedback).
    Returns (p_go, Y, R)."""
    beta, tau_gain, tau_loss, eta = params
    n = len(K)
    Q = {}
    p = np.empty(n)
    y = np.empty(n, dtype=int) if Y is None else np.asarray(Y, dtype=int)
    r = np.empty(n, dtype=int) if R is None else np.asarray(R, dtype=int)
    for i in range(n):
        k = K[i]
        q = Q.get(k)
        if q is None:
            q = [0.5, 0.5]
            Q[k] = q
        tau = tau_gain if V[i] == 1 else tau_loss
        p[i] = expit(beta * (q[1] - q[0]) + tau)
        if Y is None:
            y[i] = int(rng.random() < p[i])
            correct = int(y[i] == required_go[i])
            better = rng.random() < (p_veridical if correct else 1.0 - p_veridical)
            r[i] = int(better)
        q[y[i]] += eta * (r[i] - q[y[i]])
    return p, y, r


# ------------------------------------------------------------------------------------------------------- TWO-STEP

TRANSITION_PROB = 0.7   # common transition (task: transprob = 0.7)


def twostep_run(params, c1=None, c2=None, st=None, r=None, reward_prob=None, rng=None, n_trials=None):
    """One participant x session of the model-based / model-free task.

    params = (alpha1, forget, beta1m, beta1t, beta2, betac).
    Replay: pass the observed c1, c2 (0/1), st (1/2) and r (0/1). Simulation: pass ``reward_prob`` (trials x 2 states x
    2 actions) and ``rng``; transitions are common with probability 0.7 (spaceship 0 -> state 1, spaceship 1 -> state 2).
    Returns dict(p1, p2, c1, c2, st, r): p1 = P(c1 = 1), p2 = P(c2 = 1 | state) before the response."""
    alpha, forget, b1m, b1t, b2, bc = params
    simulate = c1 is None
    n = n_trials if simulate else len(c1)
    qt1 = np.zeros(2)
    qt2 = np.zeros((2, 2))
    tcounts = np.zeros((2, 2))
    pc = 0
    out = dict(p1=np.empty(n), p2=np.empty(n), c1=np.empty(n, dtype=int), c2=np.empty(n, dtype=int),
               st=np.empty(n, dtype=int), r=np.empty(n, dtype=int))
    for t in range(n):
        common = (tcounts[0, 0] + tcounts[1, 1] - tcounts[0, 1] - tcounts[1, 0]) > 0
        if common:
            qm = (qt2[0].max(), qt2[1].max())
        else:
            qm = (qt2[1].max(), qt2[0].max())
        p1 = expit(b1m * (qm[1] - qm[0]) + b1t * (qt1[1] - qt1[0]) + bc * pc)
        a1 = int(rng.random() < p1) if simulate else int(c1[t])
        if simulate:
            is_common = rng.random() < TRANSITION_PROB
            s2 = (1 if a1 == 0 else 2) if is_common else (2 if a1 == 0 else 1)
        else:
            s2 = int(st[t])
        pc = 2 * a1 - 1
        tcounts[a1, s2 - 1] += 1
        p2 = expit(b2 * (qt2[s2 - 1, 1] - qt2[s2 - 1, 0]))
        a2 = int(rng.random() < p2) if simulate else int(c2[t])
        rw = int(rng.random() < reward_prob[t, s2 - 1, a2]) if simulate else int(r[t])
        td2 = rw - qt2[s2 - 1, a2]
        qt1[a1] = qt1[a1] * (1 - alpha) + alpha * qt2[s2 - 1, a2] + alpha * td2
        qt2[s2 - 1, a2] = qt2[s2 - 1, a2] * (1 - alpha) + alpha * rw
        qt1[1 - a1] *= 1 - forget
        qt2[s2 - 1, 1 - a2] *= 1 - forget
        qt2[2 - s2, :] *= 1 - forget          # the state that was not visited (3 - S2 in the Stan code)
        out["p1"][t], out["p2"][t], out["c1"][t], out["c2"][t], out["st"][t], out["r"][t] = p1, p2, a1, a2, s2, rw
    return out


def twostep_params_from_latent(z):
    """Latent session values (alpha1_raw, forget_raw, beta1m_log, beta1t_log, beta2_log, betac) -> model parameters."""
    return (norm.cdf(z[0]), norm.cdf(z[1]), float(np.exp(z[2])), float(np.exp(z[3])), float(np.exp(z[4])), float(z[5]))
