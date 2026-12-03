// Age-moderated errors-in-variables model for the latent cross-session
// correlation.  Correlation varies with standardized age on Fisher's z scale,
// while the latent mean in each session has its own age slope.
data {
    int<lower=1> N;
    vector[N] theta1_hat;
    vector<lower=0>[N] se1;
    vector[N] theta2_hat;
    vector<lower=0>[N] se2;
    vector[N] age_z;
    real<lower=0> prec_mu_theta;
    real<lower=0> prec_mu_beta;
    real<lower=0> b_sigma_theta;
    real<lower=0> b_sigma_beta;
}
parameters {
    vector[2] mu;
    vector[2] beta_mean_age;
    vector<lower=0, upper=100>[2] sigma_raw;
    real<lower=-1, upper=1> rho_at_mean_age;
    real beta_rho_age;
    matrix[2, N] z;
}
transformed parameters {
    vector<lower=0>[2] sigma;
    vector<lower=-1, upper=1>[N] rho_age;
    matrix[2, N] theta_true;

    sigma[1] = sigma_raw[1] * b_sigma_theta / 100;
    sigma[2] = sigma_raw[2] * b_sigma_beta / 100;

    for (n in 1:N) {
        real rho_n = tanh(atanh(rho_at_mean_age) + beta_rho_age * age_z[n]);
        real residual_scale = sqrt(1 - square(rho_n));
        rho_age[n] = rho_n;
        theta_true[1, n] = mu[1] + beta_mean_age[1] * age_z[n]
                           + sigma[1] * z[1, n];
        theta_true[2, n] = mu[2] + beta_mean_age[2] * age_z[n]
                           + sigma[2] * (rho_n * z[1, n]
                                       + residual_scale * z[2, n]);
    }
}
model {
    mu[1] ~ normal(0, sqrt(1 / prec_mu_theta));
    mu[2] ~ normal(0, sqrt(1 / prec_mu_beta));
    beta_mean_age ~ normal(0, 10);
    rho_at_mean_age ~ uniform(-1, 1);
    beta_rho_age ~ normal(0, 1);
    to_vector(z) ~ std_normal();

    theta1_hat ~ normal(to_vector(theta_true[1, ]), se1);
    theta2_hat ~ normal(to_vector(theta_true[2, ]), se2);
}
generated quantities {
    real rho_mean_age = mean(rho_age);
    real rho_min_age = tanh(atanh(rho_at_mean_age)
                            + beta_rho_age * min(age_z));
    real rho_max_age = tanh(atanh(rho_at_mean_age)
                            + beta_rho_age * max(age_z));
}
