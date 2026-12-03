// Single-session hierarchical two-step model with lambda fixed at 1 and a
// distinct forgetting rate for unchosen/unvisited values.
//
// The original model used alpha both to update chosen values and to decay
// every unchosen value. After a zero outcome this scaled all values by the
// same factor, mechanically suppressing the no-reward transition effect in
// stay/switch PPCs. Here alpha governs learning from the chosen outcome and
// phi governs forgetting of unchosen values.

data {
    int<lower=1> N;
    int<lower=1> NS;
    array[N] int<lower=1, upper=NS> subj;
    array[N] int<lower=0, upper=1> c1;
    array[N] int<lower=0, upper=1> c2;
    array[N] int<lower=1, upper=2> st;
    array[N] int<lower=0, upper=1> r;
}

parameters {
    real alpha1_mu;
    real forget_mu;
    vector[4] beta_mu;
    vector[NS] alpha1_pr;
    vector[NS] forget_pr;
    matrix[4, NS] beta_pr;
    real<lower=0> sigma_alpha1;
    real<lower=0> sigma_forget;
    vector<lower=0>[4] sigma_beta;
}

transformed parameters {
    vector<lower=0, upper=1>[NS] alpha1;
    vector<lower=0, upper=1>[NS] forget;
    vector<lower=0>[NS] beta1m;
    vector<lower=0>[NS] beta1t;
    vector<lower=0>[NS] beta2;
    vector[NS] betac;

    for (s in 1:NS) {
        alpha1[s] = Phi(alpha1_mu + sigma_alpha1 * alpha1_pr[s]);
        forget[s] = Phi(forget_mu + sigma_forget * forget_pr[s]);
        beta1m[s] = exp(beta_mu[1] + sigma_beta[1] * beta_pr[1, s]);
        beta1t[s] = exp(beta_mu[2] + sigma_beta[2] * beta_pr[2, s]);
        beta2[s] = exp(beta_mu[3] + sigma_beta[3] * beta_pr[3, s]);
        betac[s] = beta_mu[4] + sigma_beta[4] * beta_pr[4, s];
    }
}

model {
    alpha1_mu ~ normal(0, 1.5);
    forget_mu ~ normal(0, 1.5);
    beta_mu[1:3] ~ normal(1.1, 1.0);
    beta_mu[4] ~ normal(0, 1.0);
    alpha1_pr ~ std_normal();
    forget_pr ~ std_normal();
    to_vector(beta_pr) ~ std_normal();
    sigma_alpha1 ~ normal(0, 0.5) T[0, ];
    sigma_forget ~ normal(0, 0.5) T[0, ];
    sigma_beta ~ normal(0, 0.3) T[0, ];

    array[NS] int pc;
    array[NS, 2, 2] int tcounts;
    array[NS, 2] real qm;
    array[NS, 2] real qt1;
    array[NS, 2, 2] real qt2;

    for (s in 1:NS) {
        pc[s] = 0;
        for (i in 1:2) {
            qm[s, i] = 0;
            qt1[s, i] = 0;
            for (j in 1:2) {
                tcounts[s, i, j] = 0;
                qt2[s, i, j] = 0;
            }
        }
    }

    for (n in 1:N) {
        int s = subj[n];
        int S2 = st[n];
        int A1 = c1[n];
        int A2 = c2[n];
        int Rw = r[n];
        int A1i = A1 + 1;
        int A2i = A2 + 1;
        int ns = 3 - S2;
        int common = (tcounts[s, 1, 1] + tcounts[s, 2, 2]
                    - tcounts[s, 1, 2] - tcounts[s, 2, 1]) > 0;

        qm[s, 1] = common
                   ? fmax(qt2[s, 1, 1], qt2[s, 1, 2])
                   : fmax(qt2[s, 2, 1], qt2[s, 2, 2]);
        qm[s, 2] = common
                   ? fmax(qt2[s, 2, 1], qt2[s, 2, 2])
                   : fmax(qt2[s, 1, 1], qt2[s, 1, 2]);

        target += bernoulli_logit_lpmf(A1 |
            beta1m[s] * (qm[s, 2] - qm[s, 1]) +
            beta1t[s] * (qt1[s, 2] - qt1[s, 1]) +
            betac[s] * pc[s]
        );

        pc[s] = 2 * A1 - 1;
        tcounts[s, A1i, S2] += 1;

        target += bernoulli_logit_lpmf(A2 |
            beta2[s] * (qt2[s, S2, 2] - qt2[s, S2, 1])
        );

        {
            real tdQ2 = Rw - qt2[s, S2, A2i];
            int nc1 = 3 - A1i;
            int nc2 = 3 - A2i;

            qt1[s, A1i] = qt1[s, A1i] * (1 - alpha1[s]) +
                          alpha1[s] * qt2[s, S2, A2i] +
                          alpha1[s] * tdQ2;
            qt2[s, S2, A2i] = qt2[s, S2, A2i] * (1 - alpha1[s]) +
                              alpha1[s] * Rw;

            qt1[s, nc1] *= 1 - forget[s];
            qt2[s, S2, nc2] *= 1 - forget[s];
            qt2[s, ns, 1] *= 1 - forget[s];
            qt2[s, ns, 2] *= 1 - forget[s];
        }
    }
}

generated quantities {
    vector[2 * N] log_lik;
    {
        array[NS] int pc;
        array[NS, 2, 2] int tcounts;
        array[NS, 2] real qm;
        array[NS, 2] real qt1;
        array[NS, 2, 2] real qt2;

        for (s in 1:NS) {
            pc[s] = 0;
            for (i in 1:2) {
                qm[s, i] = 0;
                qt1[s, i] = 0;
                for (j in 1:2) {
                    tcounts[s, i, j] = 0;
                    qt2[s, i, j] = 0;
                }
            }
        }

        for (n in 1:N) {
            int s = subj[n];
            int S2 = st[n];
            int A1 = c1[n];
            int A2 = c2[n];
            int Rw = r[n];
            int A1i = A1 + 1;
            int A2i = A2 + 1;
            int ns = 3 - S2;
            int common = (tcounts[s, 1, 1] + tcounts[s, 2, 2]
                        - tcounts[s, 1, 2] - tcounts[s, 2, 1]) > 0;

            qm[s, 1] = common
                       ? fmax(qt2[s, 1, 1], qt2[s, 1, 2])
                       : fmax(qt2[s, 2, 1], qt2[s, 2, 2]);
            qm[s, 2] = common
                       ? fmax(qt2[s, 2, 1], qt2[s, 2, 2])
                       : fmax(qt2[s, 1, 1], qt2[s, 1, 2]);

            log_lik[2 * n - 1] = bernoulli_logit_lpmf(A1 |
                beta1m[s] * (qm[s, 2] - qm[s, 1]) +
                beta1t[s] * (qt1[s, 2] - qt1[s, 1]) +
                betac[s] * pc[s]
            );

            pc[s] = 2 * A1 - 1;
            tcounts[s, A1i, S2] += 1;

            log_lik[2 * n] = bernoulli_logit_lpmf(A2 |
                beta2[s] * (qt2[s, S2, 2] - qt2[s, S2, 1])
            );

            {
                real tdQ2 = Rw - qt2[s, S2, A2i];
                int nc1 = 3 - A1i;
                int nc2 = 3 - A2i;

                qt1[s, A1i] = qt1[s, A1i] * (1 - alpha1[s]) +
                              alpha1[s] * qt2[s, S2, A2i] +
                              alpha1[s] * tdQ2;
                qt2[s, S2, A2i] = qt2[s, S2, A2i] * (1 - alpha1[s]) +
                                  alpha1[s] * Rw;

                qt1[s, nc1] *= 1 - forget[s];
                qt2[s, S2, nc2] *= 1 - forget[s];
                qt2[s, ns, 1] *= 1 - forget[s];
                qt2[s, ns, 2] *= 1 - forget[s];
            }
        }
    }
}
