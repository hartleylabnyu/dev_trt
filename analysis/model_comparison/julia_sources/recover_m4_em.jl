# Parameter recovery for M4 classic (split b1/b2, split b3/b4, single a1),
# same recipe as recover_m1m2_em.jl: simulate synthetic choices using the
# real subject-by-subject stimulus/valence sequence and the model's true
# EM-fitted params (pit_m4_classic_s1_em_v2.csv), refit via EM, correlate.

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

correct_action = Dict{Tuple{Int,Int},Int}()
for sub in subjects
    sub_df = s1data[s1data.subject .== sub, :]
    for k in unique(sub_df.K)
        avals = sub_df[sub_df.K .== k, :A]
        correct_action[(sub, k)] = count(==(1), avals) >= count(==(0), avals) ? 1 : 0
    end
end

true_m4 = CSV.read("pit_m4_classic_s1_em_v2.csv", DataFrame)
rng = MersenneTwister(20260810)

function simulate_m4(subject, sub_df, b1, b2, b3, b4, a1, rng)
    Q = zeros(20, 2) .+ 0.5
    K::Vector{Int} = sub_df.K; V::Vector{Int} = sub_df.V
    N = length(K)
    Ysim = zeros(Int, N); Rsim = zeros(Int, N)
    for t in 1:N
        k = K[t]; v = V[t]
        beta = v == 1 ? b1 : b2
        tau = v == 1 ? b3 : b4
        mu = beta * (Q[k,2] - Q[k,1]) + tau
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

rows = DataFrame(subject=Int[], K=Int[], Y=Int[], R=Int[], V=Int[])
for sub in subjects
    sub_df = s1data[s1data.subject .== sub, :]
    trow = true_m4[true_m4.subject .== sub, :][1, :]
    Ysim, Rsim = simulate_m4(sub, sub_df, trow.b1_mean, trow.b2_mean, trow.b3_mean, trow.b4_mean, trow.a1_mean, rng)
    append!(rows, DataFrame(subject=fill(sub, length(Ysim)), K=sub_df.K, Y=Ysim, R=Rsim, V=sub_df.V))
end
synth_m4 = rows
println("real  go-rate=", round(mean(s1data.Y), digits=3), "  outcome-rate=", round(mean(s1data.R), digits=3))
println("sim   go-rate=", round(mean(synth_m4.Y), digits=3), "  outcome-rate=", round(mean(synth_m4.R), digits=3))

function pit_m4_lik(params, data)
    b1 = 10*params[1]; b2 = 10*params[2]
    b3 = 5*params[3]; b4 = 5*params[4]
    a1 = phi(params[5])
    Q = zeros(typeof(params[1]), 20, 2) .+ 0.5
    lik = 0.0
    K::Vector{Int} = data.K; Y::Vector{Int} = data.Y; R::Vector{Int} = data.R; V::Vector{Int} = data.V
    for t = 1:length(Y)
        k = K[t]
        beta = V[t]==1 ? b1 : b2
        tau = V[t]==1 ? b3 : b4
        mu = beta * (Q[k,2] - Q[k,1]) + tau
        lik += Y[t]*mu - logsumexp([0.0, mu])
        idx = Y[t] + 1
        Q[k,idx] += a1 * (R[t] - Q[k,idx])
    end
    return -lik
end

full = false; emtol = 1e-3; X = ones(Nsubjects)
nparam = 5
pinfo = [("b1",:b1),("b2",:b1),("b3",:b5),("b4",:b5),("a1",:phi)]

synth_m4.sub = synth_m4.subject
model = EMModel(synth_m4, subjects, X, pit_m4_lik)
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

println("\n=== pit_m4_classic recovery (Pearson r, true vs recovered) ===")
for (pname,_) in pinfo
    truev = true_m4[!, Symbol(pname*"_mean")]
    recv = df[!, Symbol(pname*"_recovered")]
    r = cor(truev, recv)
    println(rpad(pname,8), " r=", round(r, digits=3))
end
CSV.write("pit_m4_classic_recovery.csv", innerjoin(true_m4, df, on=:subject, makeunique=true))
println("\nDone.")
