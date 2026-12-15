// RISK task, model m2 (rewarded / unrewarded learning rates).
// Learning rate depends on whether the risky card paid off (R = 1) or not (R = 0); initial value fixed at 0.5.
// Single-session, hierarchical over participants (same form as rstd_m9.stan).
// Parameters (participant level): b1, a1, a2.
data {
    int<lower=1> N;
    array[N] int<lower=1> J;
    array[N] int<lower=1> K;
    array[N] int<lower=0, upper=1> Y;   // choice: risky=1, safe=0
    array[N] int<lower=0, upper=1> R;   // risky outcome: win=1, lose=0
}
transformed data {
    int NJ = max(J);
    int NK = max(K);
}
parameters {
    vector[3] theta_mu;
    matrix[3, NJ] theta_pr;
    vector<lower=0>[3] sigma;
}
transformed parameters {
    vector[NJ] b1;      // inverse temperature
    vector[NJ] a1;      // learning rate, rewarded outcome
    vector[NJ] a2;      // learning rate, unrewarded outcome
    {
        matrix[NJ, 3] theta = transpose(diag_pre_multiply(sigma, theta_pr));
        b1 = (theta_mu[1] + theta[,1]) * 10;
        a1 = Phi_approx(theta_mu[2] + theta[,2]);
        a2 = Phi_approx(theta_mu[3] + theta[,3]);
    }
}
model {
    array[NJ, NK] real Q = rep_array(0.5, NJ, NK);
    vector[N] mu;
    for (n in 1:N) {
        real delta;
        real eta;
        mu[n] = b1[J[n]] * (Q[J[n], K[n]] - 0.5);
        delta = R[n] - Q[J[n], K[n]];
        eta = (R[n] == 1) ? a1[J[n]] : a2[J[n]];   // rewarded vs. unrewarded outcome
        Q[J[n], K[n]] += eta * delta;
    }
    target += bernoulli_logit_lpmf(Y | mu);
    target += normal_lpdf(theta_mu | 0, 2);
    target += std_normal_lpdf(to_vector(theta_pr));
    target += student_t_lpdf(sigma | 3, 0, 1);
}
