# Genuine leave-one-subject-out CV for PIT's M1-M6 family (session 1),
# matching RISK's "genuine leave-one-subject-out CV" methodology exactly
# (EM.jl's loocv()) so the PIT comparison uses the same currency as RISK's
# model-comparison slide, not iAIC. Likelihood functions copied verbatim
# from fit_pit_m1m2_em.jl (M1, M2) and fit_pit_m4classic_em.jl (M3, M4, M5,
# M6) -- same models already used for the "PIT task model fit" iAIC slide.

using DataFrames, CSV, SpecialFunctions, LogExpFunctions, Optim, ADTypes, ForwardDiff
using Statistics, LinearAlgebra, Distributions
using EM
using EM: loocv

s = CSV.read("PIT_subjects.csv", DataFrame)
s1data = CSV.read("PIT_Session1data.csv", DataFrame); s1data.sub = s1data.subject
subjects = s.subject
Nsubjects = length(subjects)
println("Loaded $Nsubjects subjects, $(nrow(s1data)) s1 trials")

phi(x) = 0.5 + 0.5 * erf(x / sqrt(2))

function pit_m1_lik(params, data)
    b1 = 10*params[1]
    a1 = phi(params[2])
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
    b1 = 10*params[1]
    tau = 5*params[2]
    a1 = phi(params[3])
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

function pit_m3_lik(params, data)
    b1 = 10*params[1]
    b3 = 5*params[2]; b4 = 5*params[3]
    a1 = phi(params[4])
    Q = zeros(typeof(params[1]), 20, 2) .+ 0.5
    lik = 0.0
    K::Vector{Int} = data.K; Y::Vector{Int} = data.Y; R::Vector{Int} = data.R; V::Vector{Int} = data.V
    for t = 1:length(Y)
        k = K[t]
        tau = V[t]==1 ? b3 : b4
        mu = b1*(Q[k,2]-Q[k,1]) + tau
        lik += Y[t]*mu - logsumexp([0.0,mu])
        idx = Y[t]+1
        delta = R[t] - Q[k,idx]
        Q[k,idx] += a1*delta
    end
    return -lik
end

function pit_m5_lik(params, data)
    b1 = 10*params[1]
    b3 = 5*params[2]; b4 = 5*params[3]
    a1 = phi(params[4]); a2 = phi(params[5])
    Q = zeros(typeof(params[1]), 20, 2) .+ 0.5
    lik = 0.0
    K::Vector{Int} = data.K; Y::Vector{Int} = data.Y; R::Vector{Int} = data.R; V::Vector{Int} = data.V
    for t = 1:length(Y)
        k = K[t]
        tau = V[t]==1 ? b3 : b4
        eta = V[t]==1 ? a1 : a2
        mu = b1*(Q[k,2]-Q[k,1]) + tau
        lik += Y[t]*mu - logsumexp([0.0,mu])
        idx = Y[t]+1
        delta = R[t] - Q[k,idx]
        Q[k,idx] += eta*delta
    end
    return -lik
end

function pit_m6_lik(params, data)
    b1 = 10*params[1]; b2 = 10*params[2]
    b3 = 5*params[3]; b4 = 5*params[4]
    a1 = phi(params[5]); a2 = phi(params[6])
    Q = zeros(typeof(params[1]), 20, 2) .+ 0.5
    lik = 0.0
    K::Vector{Int} = data.K; Y::Vector{Int} = data.Y; R::Vector{Int} = data.R; V::Vector{Int} = data.V
    for t = 1:length(Y)
        k = K[t]
        beta = V[t]==1 ? b1 : b2
        tau = V[t]==1 ? b3 : b4
        eta = V[t]==1 ? a1 : a2
        mu = beta*(Q[k,2]-Q[k,1]) + tau
        lik += Y[t]*mu - logsumexp([0.0,mu])
        idx = Y[t]+1
        delta = R[t] - Q[k,idx]
        Q[k,idx] += eta*delta
    end
    return -lik
end

function pit_m4_classic_lik(params, data)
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
        mu = beta*(Q[k,2]-Q[k,1]) + tau
        lik += Y[t]*mu - logsumexp([0.0,mu])
        idx = Y[t]+1
        delta = R[t] - Q[k,idx]
        Q[k,idx] += a1*delta
    end
    return -lik
end

registry = Dict(
    "pit_m1" => (pit_m1_lik, 2),
    "pit_m2" => (pit_m2_lik, 3),
    "pit_m3" => (pit_m3_lik, 4),
    "pit_m4" => (pit_m4_classic_lik, 5),
    "pit_m5" => (pit_m5_lik, 5),
    "pit_m6" => (pit_m6_lik, 6),
)
ORDER = ["pit_m1", "pit_m2", "pit_m3", "pit_m4", "pit_m5", "pit_m6"]

full = false; emtol = 1e-3; X = ones(Nsubjects)
results = Dict{String,Vector{Float64}}()

for name in ORDER
    likfun, nparam = registry[name]
    println("\n=== $name: full-sample fit ===")
    model = EMModel(s1data, subjects, X, likfun)
    fit = em(model; startbetas=zeros(1,nparam), startsigma=ones(nparam), emtol=emtol, full=full, maxiter=1000)
    println("full-sample iaic = ", iaic(fit))

    println("=== $name: genuine LOSO-CV ($Nsubjects held-out refits) ===")
    t = @elapsed liks = loocv(fit; emtol=emtol, full=full, maxiter=100)
    n_nan = sum(isnan.(liks))
    total = sum(filter(!isnan, liks))
    println("\n$name: total held-out log-lik = $(round(total,digits=1))  ($(Nsubjects-n_nan)/$Nsubjects subjects, $(n_nan) failed)  [$(round(t,digits=1))s]")
    results[name] = liks
    CSV.write("$(name)_loocv_s1.csv", DataFrame(subject=subjects, heldout_loglik=liks))
end

println("\n=== GENUINE LOSO-CV SUMMARY (higher = better generalization) ===")
for name in ORDER
    liks = results[name]
    total = sum(filter(!isnan, liks))
    println(rpad(name,8), " total held-out log-lik = ", round(total,digits=1))
end
println("\nDone.")
