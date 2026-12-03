# Parameter recovery for M1 and M2 (Zorowitz et al. 2025), fit via EM.
# Ground truth = real session-1 EM per-subject fits (pit_m1_s1_em.csv /
# pit_m2_s1_em.csv). Simulate synthetic choices trial-by-trial using the
# REAL subject-by-subject stimulus (K) sequence from PIT_Session1data.csv
# (same design, same trial order per subject) and each model's own
# generative process with the TRUE fitted params. Reward is generated from
# the task's real 80/20 contingency, using the objectively-correct action
# per (subject, stimulus) read directly off the data's own `A` column
# (constant per subject-stimulus pair in >99.7% of rows -- the few
# exceptions are data-entry noise, resolved via majority vote). Then refit
# the same model via EM on the synthetic data and correlate recovered vs.
# true per-subject parameters -- same recipe used earlier for M3/M5/M6.

using DataFrames, CSV, SpecialFunctions, LogExpFunctions, Optim, ADTypes, ForwardDiff
using Statistics, LinearAlgebra, Distributions, Random
using EM

s = CSV.read("PIT_subjects.csv", DataFrame)
s1data = CSV.read("PIT_Session1data.csv", DataFrame)
subjects = s.subject
Nsubjects = length(subjects)
println("Loaded $Nsubjects subjects, $(nrow(s1data)) s1 trials")

phi(x) = 0.5 + 0.5 * erf(x / sqrt(2))
normpdf(x) = exp(-x^2 / 2) / sqrt(2 * pi)

# correct action per (subject, K), via majority vote of the real A column
correct_action = Dict{Tuple{Int,Int},Int}()
for sub in subjects
    sub_df = s1data[s1data.subject .== sub, :]
    for k in unique(sub_df.K)
        avals = sub_df[sub_df.K .== k, :A]
        correct_action[(sub, k)] = count(==(1), avals) >= count(==(0), avals) ? 1 : 0
    end
end

true_m1 = CSV.read("pit_m1_s1_em.csv", DataFrame)
true_m2 = CSV.read("pit_m2_s1_em.csv", DataFrame)

rng = MersenneTwister(20260810)

function simulate_choices(subject, sub_df, b1, tau, a1, rng)
    Q = zeros(20, 2) .+ 0.5
    K::Vector{Int} = sub_df.K
    N = length(K)
    Ysim = zeros(Int, N); Rsim = zeros(Int, N)
    for t in 1:N
        k = K[t]
        mu = b1 * (Q[k,2] - Q[k,1]) + tau
        p = 1 / (1 + exp(-mu))
        y = rand(rng) < p ? 1 : 0
        Ysim[t] = y
        good = y == correct_action[(subject, k)]
        r = rand(rng) < (good ? 0.8 : 0.2) ? 1 : 0
        Rsim[t] = r
        idx = y + 1
        Q[k, idx] += a1 * (r - Q[k, idx])
    end
    return Ysim, Rsim
end

function build_synth(true_df, tau_col)
    rows = DataFrame(subject=Int[], K=Int[], Y=Int[], R=Int[])
    for sub in subjects
        sub_df = s1data[s1data.subject .== sub, :]
        trow = true_df[true_df.subject .== sub, :][1, :]
        b1 = trow.b1_mean
        tau = tau_col === nothing ? 0.0 : trow[tau_col]
        a1 = trow.a1_mean
        Ysim, Rsim = simulate_choices(sub, sub_df, b1, tau, a1, rng)
        append!(rows, DataFrame(subject=fill(sub, length(Ysim)), K=sub_df.K, Y=Ysim, R=Rsim))
    end
    return rows
end

println("\n--- sanity check: simulated vs real aggregate rates ---")
println("real  go-rate=", round(mean(s1data.Y), digits=3), "  outcome-rate=", round(mean(s1data.R), digits=3))

function pit_m1_lik(params, data)
    b1 = 10*params[1]; a1 = phi(params[2])
    Q = zeros(typeof(params[1]), 20, 2) .+ 0.5
    lik = 0.0
    K::Vector{Int} = data.K; Y::Vector{Int} = data.Y; R::Vector{Int} = data.R
    for t = 1:length(Y)
        k = K[t]
        mu = b1 * (Q[k,2] - Q[k,1])
        lik += Y[t]*mu - logsumexp([0.0, mu])
        idx = Y[t] + 1
        Q[k,idx] += a1 * (R[t] - Q[k,idx])
    end
    return -lik
end

function pit_m2_lik(params, data)
    b1 = 10*params[1]; tau = 5*params[2]; a1 = phi(params[3])
    Q = zeros(typeof(params[1]), 20, 2) .+ 0.5
    lik = 0.0
    K::Vector{Int} = data.K; Y::Vector{Int} = data.Y; R::Vector{Int} = data.R
    for t = 1:length(Y)
        k = K[t]
        mu = b1 * (Q[k,2] - Q[k,1]) + tau
        lik += Y[t]*mu - logsumexp([0.0, mu])
        idx = Y[t] + 1
        Q[k,idx] += a1 * (R[t] - Q[k,idx])
    end
    return -lik
end

full = false; emtol = 1e-3; X = ones(Nsubjects)

function refit_and_recover(name, likfun, nparam, pinfo, synth_df, true_df)
    synth_df = copy(synth_df); synth_df.sub = synth_df.subject
    model = EMModel(synth_df, subjects, X, likfun)
    fit = em(model; startbetas=zeros(1,nparam), startsigma=ones(nparam), emtol=emtol, full=full, maxiter=1000)
    df = DataFrame(subject=subjects)
    for (j,(pname,tr)) in enumerate(pinfo)
        m = zeros(Nsubjects)
        for i in 1:Nsubjects
            x = fit.x[i,j]
            if tr==:b1; m[i]=10*x
            elseif tr==:b5; m[i]=5*x
            elseif tr==:phi; m[i]=phi(x)
            end
        end
        df[!, Symbol(pname*"_recovered")] = m
    end
    println("\n=== $name recovery (Pearson r, true vs recovered) ===")
    for (pname,_) in pinfo
        truev = true_df[!, Symbol(pname*"_mean")]
        recv = df[!, Symbol(pname*"_recovered")]
        r = cor(truev, recv)
        println(rpad(pname,8), " r=", round(r, digits=3))
    end
    CSV.write("$(name)_recovery.csv", innerjoin(true_df, df, on=:subject, makeunique=true))
    return df
end

println("\n--- M1 recovery ---")
synth_m1 = build_synth(true_m1, nothing)
println("sim   go-rate=", round(mean(synth_m1.Y), digits=3), "  outcome-rate=", round(mean(synth_m1.R), digits=3))
refit_and_recover("pit_m1", pit_m1_lik, 2, [("b1",:b1),("a1",:phi)], synth_m1, true_m1)

println("\n--- M2 recovery ---")
synth_m2 = build_synth(true_m2, :tau_mean)
println("sim   go-rate=", round(mean(synth_m2.Y), digits=3), "  outcome-rate=", round(mean(synth_m2.R), digits=3))
refit_and_recover("pit_m2", pit_m2_lik, 3, [("b1",:b1),("tau",:b5),("a1",:phi)], synth_m2, true_m2)

println("\nDone.")
