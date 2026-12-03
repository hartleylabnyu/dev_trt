// Non-centred errors-in-variables model for an attenuation-corrected
// cross-session correlation. The LKJ(1) prior is uniform over rho in the
// two-dimensional case and therefore matches the original analysis prior.
data {
    int<lower=1> N;
    vector[N] theta1_hat;
    vector<lower=0>[N] se1;
    vector[N] theta2_hat;
    vector<lower=0>[N] se2;
    real<lower=0> prec_mu_theta;
    real<lower=0> prec_mu_beta;
    real<lower=0> b_sigma_theta;
    real<lower=0> b_sigma_beta;
}
parameters {
    vector[2] mu;
    vector<lower=0, upper=100>[2] sigma_raw;
    cholesky_factor_corr[2] L_Omega;
    matrix[2, N] z;
}
transformed parameters {
    vector<lower=0>[2] sigma;
    matrix[2, N] theta_true;
    sigma[1] = sigma_raw[1] * b_sigma_theta / 100;
    sigma[2] = sigma_raw[2] * b_sigma_beta / 100;
    theta_true = rep_matrix(mu, N)
                 + diag_pre_multiply(sigma, L_Omega) * z;
}
model {
    mu[1] ~ normal(0, sqrt(1 / prec_mu_theta));
    mu[2] ~ normal(0, sqrt(1 / prec_mu_beta));
    L_Omega ~ lkj_corr_cholesky(1);
    to_vector(z) ~ std_normal();
    theta1_hat ~ normal(to_vector(theta_true[1, ]), se1);
    theta2_hat ~ normal(to_vector(theta_true[2, ]), se2);
}
generated quantities {
    corr_matrix[2] Omega = multiply_lower_tri_self_transpose(L_Omega);
    real rho = Omega[1, 2];
}
