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
    vector[4] theta_mu;
    matrix[4, NJ] theta_pr;
    vector<lower=0>[4] sigma;
}
transformed parameters {
    vector[NJ] b1;         // inverse temperature
    vector[NJ] a_conf;     // confirmatory learning rate
    vector[NJ] a_disc;     // disconfirmatory learning rate
    vector[NJ] q0;         // fitted initial risky value
    {
        matrix[NJ, 4] theta = transpose(diag_pre_multiply(sigma, theta_pr));
        b1 = (theta_mu[1] + theta[,1]) * 10;
        a_conf = Phi_approx(theta_mu[2] + theta[,2]);
        a_disc = Phi_approx(theta_mu[3] + theta[,3]);
        q0 = Phi_approx(theta_mu[4] + theta[,4]);
    }
}
model {
    array[NJ, NK] real Q = to_array_2d(rep_matrix(q0, NK));
    vector[N] mu;
    for (n in 1:N) {
        real delta;
        real eta;
        int confirm;
        mu[n] = b1[J[n]] * (Q[J[n], K[n]] - 0.5);
        delta = R[n] - Q[J[n], K[n]];
        confirm = ((Y[n] == 1 && delta > 0) || (Y[n] == 0 && delta < 0));
        if (delta == 0) {
            eta = 0;
        } else {
            eta = confirm ? a_conf[J[n]] : a_disc[J[n]];
        }
        Q[J[n], K[n]] += eta * delta;
    }
    target += bernoulli_logit_lpmf(Y | mu);
    target += normal_lpdf(theta_mu | 0, 2);
    target += std_normal_lpdf(to_vector(theta_pr));
    target += student_t_lpdf(sigma | 3, 0, 1);
}
