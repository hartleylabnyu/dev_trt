// Plain (single-session, non-hierarchical-across-sessions) version of pgng_m3_sh, for
// independent per-session fits (needed by the Bayesian attenuation-correction pipeline,
// which requires each session's posterior mean + SE from a fit that does not share any
// parameter across sessions). Same per-trial likelihood as pgng_m3_sh (single beta, single
// eta, tau split by valence only), but with the session-common/session-divergent (theta_c/
// theta_d) hierarchical split removed -- just one set of subject-level parameters around one
// population mean, matching how rstd_m9.stan relates to rstd_m9_sh.stan for RISK.

data {

    // Metadata
    int<lower=1>  N;                        // Number of total observations
    array[N] int<lower=1>  J;               // Subject-indicator per observation
    array[N] int<lower=1>  K;               // Bandit-indicator per observation

    // Data
    array[N] int<lower=0, upper=1>  Y;      // Response (go = 1, no-go = 0)
    array[N] int<lower=0, upper=1>  R;      // Outcome (better = 1, worse = 0)
    array[N] int<lower=0, upper=1>  V;      // Valence (positive = 1, negative = 0)

}
transformed data {

    int  NJ = max(J);                       // Number of total subjects
    int  NK = max(K);                       // Number of total bandits

}
parameters {

    vector[4]     theta_mu;                 // Population-level effects
    matrix[4,NJ]  theta_pr;                 // Standardized subject-level effects
    vector<lower=0>[4] sigma;               // Subject-level standard deviations

}
transformed parameters {

    vector[NJ]  b1;                         // Inverse temperature (shared across valence)
    vector[NJ]  b3;                         // Go bias, gain context (tau_gain)
    vector[NJ]  b4;                         // Go bias, loss context (tau_loss)
    vector[NJ]  a1;                         // Learning rate (shared across valence)

    {

    matrix[NJ,4] theta = transpose(diag_pre_multiply(sigma, theta_pr));

    b1 = (theta_mu[1] + theta[,1]) * 10;
    b3 = (theta_mu[2] + theta[,2]) * 5;
    b4 = (theta_mu[3] + theta[,3]) * 5;
    a1 = Phi_approx(theta_mu[4] + theta[,4]);

    }

}
model {

    // Initialize Q-values
    array[NJ, NK, 2] real Q;
    Q[,,1] = rep_array(0.5, NJ, NK);
    Q[,,2] = rep_array(0.5, NJ, NK);

    // Construct linear predictor
    vector[N] mu;
    for (n in 1:N) {

        real beta = b1[J[n]];
        real tau  = (V[n] == 1) ? b3[J[n]] : b4[J[n]];
        real eta  = a1[J[n]];

        mu[n] = beta * (Q[J[n],K[n],2] - Q[J[n],K[n],1]) + tau;

        real delta = R[n] - Q[J[n],K[n],Y[n]+1];
        Q[J[n],K[n],Y[n]+1] += eta * delta;

    }

    // Likelihood
    target += bernoulli_logit_lpmf(Y | mu);

    // Priors
    target += std_normal_lpdf(theta_mu);
    target += std_normal_lpdf(to_vector(theta_pr));
    target += student_t_lpdf(sigma | 3, 0, 1);

}
generated quantities {

    real  b1_mu = theta_mu[1] * 10;
    real  b3_mu = theta_mu[2] * 5;
    real  b4_mu = theta_mu[3] * 5;
    real  a1_mu = Phi_approx(theta_mu[4]);

}
