// PIT task (Go/No-Go), model M2 (static go bias).
// Inverse temperature and learning rate shared across valence; one go bias tau shared across valence.
// Single-session, hierarchical over participants (same form as pgng_m3.stan).
// Parameters (participant level): b1, tau, a1.

data {

    // Metadata
    int<lower=1>  N;                        // Number of total observations
    array[N] int<lower=1>  J;               // Subject-indicator per observation
    array[N] int<lower=1>  K;               // Stimulus-indicator per observation

    // Data
    array[N] int<lower=0, upper=1>  Y;      // Response (go = 1, no-go = 0)
    array[N] int<lower=0, upper=1>  R;      // Outcome (better = 1, worse = 0)
    array[N] int<lower=0, upper=1>  V;      // Valence (positive = 1, negative = 0)

}
transformed data {

    int  NJ = max(J);                       // Number of total subjects
    int  NK = max(K);                       // Number of total stimuli

}
parameters {

    vector[3]     theta_mu;                 // Population-level effects
    matrix[3,NJ]  theta_pr;                 // Standardized subject-level effects
    vector<lower=0>[3] sigma;               // Subject-level standard deviations

}
transformed parameters {

    vector[NJ]  b1;  // Inverse temperature
    vector[NJ]  tau; // Go bias (shared across valence)
    vector[NJ]  a1;  // Learning rate

    {

    matrix[NJ,3] theta = transpose(diag_pre_multiply(sigma, theta_pr));

    b1 = (theta_mu[1] + theta[,1]) * 10;
    tau = (theta_mu[2] + theta[,2]) * 5;
    a1 = Phi_approx(theta_mu[3] + theta[,3]);

    }

}
model {

    // Initialize Q-values (no-go in slot 1, go in slot 2)
    array[NJ, NK, 2] real Q;
    Q[,,1] = rep_array(0.5, NJ, NK);
    Q[,,2] = rep_array(0.5, NJ, NK);

    // Construct linear predictor
    vector[N] mu;
    for (n in 1:N) {

        real beta = b1[J[n]];
        real eta  = a1[J[n]];

        mu[n] = beta * (Q[J[n],K[n],2] - Q[J[n],K[n],1]) + tau[J[n]];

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
    real  tau_mu = theta_mu[2] * 5;
    real  a1_mu = Phi_approx(theta_mu[3]);

}
