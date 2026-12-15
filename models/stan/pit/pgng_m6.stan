// PIT task (Go/No-Go), model M6 (fully valence-specific).
// Inverse temperature (b1 / b2), go bias (b3 / b4) and learning rate (a1 / a2) all split by valence (positive / negative).
// Single-session, hierarchical over participants (same form as pgng_m3.stan).
// Parameters (participant level): b1, b2, b3, b4, a1, a2.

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

    vector[6]     theta_mu;                 // Population-level effects
    matrix[6,NJ]  theta_pr;                 // Standardized subject-level effects
    vector<lower=0>[6] sigma;               // Subject-level standard deviations

}
transformed parameters {

    vector[NJ]  b1;  // Inverse temperature, positive valence
    vector[NJ]  b2;  // Inverse temperature, negative valence
    vector[NJ]  b3;  // Go bias, gain context
    vector[NJ]  b4;  // Go bias, loss context
    vector[NJ]  a1;  // Learning rate, positive valence
    vector[NJ]  a2;  // Learning rate, negative valence

    {

    matrix[NJ,6] theta = transpose(diag_pre_multiply(sigma, theta_pr));

    b1 = (theta_mu[1] + theta[,1]) * 10;
    b2 = (theta_mu[2] + theta[,2]) * 10;
    b3 = (theta_mu[3] + theta[,3]) * 5;
    b4 = (theta_mu[4] + theta[,4]) * 5;
    a1 = Phi_approx(theta_mu[5] + theta[,5]);
    a2 = Phi_approx(theta_mu[6] + theta[,6]);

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

        real beta = (V[n] == 1) ? b1[J[n]] : b2[J[n]];
        real tau  = (V[n] == 1) ? b3[J[n]] : b4[J[n]];
        real eta  = (V[n] == 1) ? a1[J[n]] : a2[J[n]];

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
    real  b2_mu = theta_mu[2] * 10;
    real  b3_mu = theta_mu[3] * 5;
    real  b4_mu = theta_mu[4] * 5;
    real  a1_mu = Phi_approx(theta_mu[5]);
    real  a2_mu = Phi_approx(theta_mu[6]);

}
