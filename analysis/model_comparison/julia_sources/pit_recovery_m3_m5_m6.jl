# PIT parameter recovery for M3, M5 and M6 using the SAME recipe as M1/M2/M4
# (recover_m1m2_em.jl, recover_m4_em.jl): ground truth = each model's real session-1
# EM fit (pit_mX_s1_em_v2.csv); simulate choices AND outcomes on the real stimulus/valence
# sequence (80/20 contingency via the objectively correct action); refit via EM; correlate.
# The older pit_m3/m5_recovery.csv drew true parameters from narrow uniform ranges
# (b1 in 0.3-1.8), a different regime, so it is not comparable with M1/M2/M4.
using DataFrames, CSV, SpecialFunctions, LogExpFunctions, Optim, ADTypes, ForwardDiff
using Statistics, LinearAlgebra, Distributions, Random
using EM

const SRC = @__DIR__
s = CSV.read(joinpath(SRC, "PIT_subjects.csv"), DataFrame)
s1data = CSV.read(joinpath(SRC, "PIT_Session1data.csv"), DataFrame)
subjects = s.subject
Nsubjects = length(subjects)
println("Loaded $Nsubjects subjects, $(nrow(s1data)) s1 trials")
phi(x) = 0.5 + 0.5 * erf(x / sqrt(2))

correct_action = Dict{Tuple{Int,Int},Int}()
for sub in subjects
    sub_df = s1data[s1data.subject .== sub, :]
    for k in unique(sub_df.K)
        avals = sub_df[sub_df.K .== k, :A]
        correct_action[(sub, k)] = count(==(1), avals) >= count(==(0), avals) ? 1 : 0
    end
end

# generic PIT likelihood: p = (b1,b2,b3,b4,a1,a2) expanded per model
function make_lik(model)
    function lik(params, data)
        if model == "m3"
            b1 = 10*params[1]; b2 = b1; b3 = 5*params[2]; b4 = 5*params[3]; a1 = phi(params[4]); a2 = a1
        elseif model == "m5"
            b1 = 10*params[1]; b2 = b1; b3 = 5*params[2]; b4 = 5*params[3]; a1 = phi(params[4]); a2 = phi(params[5])
        else
            b1 = 10*params[1]; b2 = 10*params[2]; b3 = 5*params[3]; b4 = 5*params[4]; a1 = phi(params[5]); a2 = phi(params[6])
        end
        Q = zeros(typeof(params[1]), 20, 2) .+ 0.5
        ll = 0.0
        K::Vector{Int} = data.K; Y::Vector{Int} = data.Y; R::Vector{Int} = data.R; V::Vector{Int} = data.V
        for t = 1:length(Y)
            k = K[t]; beta = V[t]==1 ? b1 : b2; tau = V[t]==1 ? b3 : b4; eta = V[t]==1 ? a1 : a2
            mu = beta*(Q[k,2]-Q[k,1]) + tau
            ll += Y[t]*mu - logsumexp([0.0, mu])
            idx = Y[t]+1; Q[k,idx] += eta*(R[t]-Q[k,idx])
        end
        return -ll
    end
    return lik
end

function simulate(subject, sub_df, b1, b2, b3, b4, a1, a2, rng)
    Q = zeros(20, 2) .+ 0.5
    K::Vector{Int} = sub_df.K; V::Vector{Int} = sub_df.V
    N = length(K); Ysim = zeros(Int, N); Rsim = zeros(Int, N)
    for t in 1:N
        k = K[t]; v = V[t]
        beta = v == 1 ? b1 : b2; tau = v == 1 ? b3 : b4; eta = v == 1 ? a1 : a2
        mu = beta*(Q[k,2]-Q[k,1]) + tau
        y = rand(rng) < 1/(1+exp(-mu)) ? 1 : 0
        Ysim[t] = y
        good = y == correct_action[(subject, k)]
        r = rand(rng) < (good ? 0.8 : 0.2) ? 1 : 0
        Rsim[t] = r
        idx = y+1; Q[k,idx] += eta*(r-Q[k,idx])
    end
    return Ysim, Rsim
end

specs = Dict(
    "m3" => (["b1","b3","b4","a1"], [:b1,:b5,:b5,:phi]),
    "m5" => (["b1","b3","b4","a1","a2"], [:b1,:b5,:b5,:phi,:phi]),
    "m6" => (["b1","b2","b3","b4","a1","a2"], [:b1,:b1,:b5,:b5,:phi,:phi]),
)
rng = MersenneTwister(20261021)
for model in ["m3", "m5", "m6"]
    println("\n=== PIT $model recovery (from real EM fits) ===")
    pnames, trans = specs[model]
    true_df = CSV.read(joinpath(SRC, "pit_$(model)_s1_em_v2.csv"), DataFrame)
    rows = DataFrame(subject=Int[], K=Int[], Y=Int[], R=Int[], V=Int[])
    for sub in subjects
        sub_df = s1data[s1data.subject .== sub, :]
        t = true_df[true_df.subject .== sub, :][1, :]
        b1 = t.b1_mean; b2 = model=="m6" ? t.b2_mean : b1
        a1 = t.a1_mean; a2 = model=="m3" ? a1 : t.a2_mean
        Ysim, Rsim = simulate(sub, sub_df, b1, b2, t.b3_mean, t.b4_mean, a1, a2, rng)
        append!(rows, DataFrame(subject=fill(sub, length(Ysim)), K=sub_df.K, Y=Ysim, R=Rsim, V=sub_df.V))
    end
    rows.sub = rows.subject
    println("real go-rate=", round(mean(s1data.Y), digits=3), "  sim go-rate=", round(mean(rows.Y), digits=3))
    nparam = length(pnames)
    fit = em(EMModel(rows, subjects, ones(Nsubjects), make_lik(model)); startbetas=zeros(1,nparam),
             startsigma=ones(nparam), emtol=1e-3, full=false, maxiter=1000)
    df = DataFrame(subject=subjects)
    for (j, (pn, tr)) in enumerate(zip(pnames, trans))
        df[!, Symbol(pn*"_recovered")] = [tr==:b1 ? 10*fit.x[i,j] : tr==:b5 ? 5*fit.x[i,j] : phi(fit.x[i,j]) for i in 1:Nsubjects]
    end
    for pn in pnames
        println(rpad(pn, 6), " r=", round(cor(true_df[!, Symbol(pn*"_mean")], df[!, Symbol(pn*"_recovered")]), digits=3))
    end
    CSV.write("pit_$(model)_recovery_fromfits.csv", innerjoin(true_df, df, on=:subject))
end
println("\nDone.")
