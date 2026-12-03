// One participant (both sessions) of pgng_m3_sh with FIXED group-level parameters (theta_mu, sigma):
// the participant-level posterior of the hierarchical model given its hyperparameters. Used for a quick recovery check
// without refitting the whole hierarchy.
data {
    int<lower=1> N;
    array[N] int<lower=1> K;
    array[N] int<lower=1, upper=2> M;
    array[N] int<lower=0, upper=1> Y;
    array[N] int<lower=0, upper=1> R;
    array[N] int<lower=0, upper=1> V;
    matrix[4,2] theta_mu;
    matrix<lower=0>[4,2] sigma;
}
transformed data {
    int NK = max(K);
}
parameters {
    vector[4] theta_c_pr;
    vector[4] theta_d_pr;
}
transformed parameters {
    vector[2] b1;
    vector[2] b3;
    vector[2] b4;
    vector[2] a1;
    {
        vector[4] tc = sigma[,1] .* theta_c_pr;
        vector[4] td = sigma[,2] .* theta_d_pr;
        b1[1] = (theta_mu[1,1] + tc[1] - td[1]) * 10;
        b1[2] = (theta_mu[1,2] + tc[1] + td[1]) * 10;
        b3[1] = (theta_mu[2,1] + tc[2] - td[2]) * 5;
        b3[2] = (theta_mu[2,2] + tc[2] + td[2]) * 5;
        b4[1] = (theta_mu[3,1] + tc[3] - td[3]) * 5;
        b4[2] = (theta_mu[3,2] + tc[3] + td[3]) * 5;
        a1[1] = Phi_approx(theta_mu[4,1] + tc[4] - td[4]);
        a1[2] = Phi_approx(theta_mu[4,2] + tc[4] + td[4]);
    }
}
model {
    array[NK, 2, 2] real Q;
    Q[,,1] = rep_array(0.5, NK, 2);
    Q[,,2] = rep_array(0.5, NK, 2);
    vector[N] mu;
    for (n in 1:N) {
        real beta = b1[M[n]];
        real tau = (V[n] == 1) ? b3[M[n]] : b4[M[n]];
        real eta = a1[M[n]];
        mu[n] = beta * (Q[K[n], M[n], 2] - Q[K[n], M[n], 1]) + tau;
        real delta = R[n] - Q[K[n], M[n], Y[n] + 1];
        Q[K[n], M[n], Y[n] + 1] += eta * delta;
    }
    target += bernoulli_logit_lpmf(Y | mu);
    target += std_normal_lpdf(theta_c_pr);
    target += std_normal_lpdf(theta_d_pr);
}
