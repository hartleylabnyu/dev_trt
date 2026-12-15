// RISK task, model m1 (one learning rate).
// One learning rate; initial value of the risky card fixed at 0.5.
// Single-session, hierarchical over participants (same form as rstd_m9.stan).
// Parameters (participant level): b1, a1.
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
    vector[2] theta_mu;
    matrix[2, NJ] theta_pr;
    vector<lower=0>[2] sigma;
}
transformed parameters {
    vector[NJ] b1;      // inverse temperature
    vector[NJ] a1;      // learning rate
    {
        matrix[NJ, 2] theta = transpose(diag_pre_multiply(sigma, theta_pr));
        b1 = (theta_mu[1] + theta[,1]) * 10;
        a1 = Phi_approx(theta_mu[2] + theta[,2]);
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
        eta = a1[J[n]];
        Q[J[n], K[n]] += eta * delta;
    }
    target += bernoulli_logit_lpmf(Y | mu);
    target += normal_lpdf(theta_mu | 0, 2);
    target += std_normal_lpdf(to_vector(theta_pr));
    target += student_t_lpdf(sigma | 3, 0, 1);
}
