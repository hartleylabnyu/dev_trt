# PIT M1 and M2 from Zorowitz, Karni, Paredes, Daw & Niv (2025, Computational
# Psychiatry 9(1):231-252) -- the bottom two rungs of their nested model
# family (M3=our m3, M5=our m5, M6=our m6, M4=our m4_classic, all reused
# elsewhere in this project). Fit via EM/Laplace, session 1 only, to slot
# into the same classical_1_model_fit_waic panel.
#
# Per their Methods (Eq. 1-2, and the paragraph introducing M1/M2):
#   M1: single outcome sensitivity beta (beta+ = beta-), single learning
#       rate eta (eta+ = eta-), NO bias (tau+ = tau- = 0), no lapse.
#       p(go) = logit^-1( beta*(Q(go)-Q(nogo)) )
#   M2: adds a single STATIC action bias tau shared across outcome domains
#       (tau+ = tau-), still single beta and single eta.
#       p(go) = logit^-1( beta*(Q(go)-Q(nogo)) + tau )
# Q(action) <- eta*(r - Q(action)), Q initialized to 0.5, same uncoupled
# per-stimulus (20-exemplar) mechanism used for m3/m5/m6/m4_classic in this
# project. r coded 1 for the better of the two possible outcomes, 0 for the
# worse -- matches our existing R column exactly.

using DataFrames, CSV, SpecialFunctions, LogExpFunctions, Optim, ADTypes, ForwardDiff
using Statistics, LinearAlgebra, Distributions
using EM

s = CSV.read("PIT_subjects.csv", DataFrame)
s1data = CSV.read("PIT_Session1data.csv", DataFrame); s1data.sub = s1data.subject
subjects = s.subject
Nsubjects = length(subjects)
println("Loaded $Nsubjects subjects, $(nrow(s1data)) s1 trials")

phi(x) = 0.5 + 0.5 * erf(x / sqrt(2))
normpdf(x) = exp(-x^2 / 2) / sqrt(2 * pi)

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

registry = Dict(
    "pit_m1" => (pit_m1_lik, 2, [("b1",:b1),("a1",:phi)]),
    "pit_m2" => (pit_m2_lik, 3, [("b1",:b1),("tau",:b5),("a1",:phi)]),
)

full = false; emtol = 1e-3; X = ones(Nsubjects)

function fit_and_extract(likfun, nparam, pinfo, data, tag)
    model = EMModel(data, subjects, X, likfun)
    fit = em(model; startbetas=zeros(1,nparam), startsigma=ones(nparam), emtol=emtol, full=full, maxiter=1000)
    iaic_val = iaic(fit)
    println("IAIC_RESULT $tag $iaic_val")
    df = DataFrame(subject=subjects)
    for (j,(pname,tr)) in enumerate(pinfo)
        m = zeros(Nsubjects); se = zeros(Nsubjects)
        for i in 1:Nsubjects
            x = fit.x[i,j]; hii = fit.h[j,j,i]
            se_raw = hii >= 0 ? sqrt(hii) : NaN
            if tr==:b1; m[i]=10*x; se[i]=10*se_raw
            elseif tr==:b5; m[i]=5*x; se[i]=5*se_raw
            elseif tr==:phi; m[i]=phi(x); se[i]=normpdf(x)*se_raw
            end
        end
        df[!, Symbol(pname*"_mean")] = m
        df[!, Symbol(pname*"_se")] = se
    end
    return fit, df, iaic_val
end

results = Dict()
for name in ["pit_m1", "pit_m2"]
    likfun, nparam, pinfo = registry[name]
    println("\n=== $name session 1 ===")
    fit1, df1, iaic1 = fit_and_extract(likfun, nparam, pinfo, s1data, "$name s1")
    CSV.write("$(name)_s1_em.csv", df1)
    results[name] = iaic1
    println("--- $name naive param summary ---")
    for (pname,_) in pinfo
        v = df1[!, Symbol(pname*"_mean")]
        println(rpad(pname,8), " mean=", round(mean(v),digits=3), " sd=", round(std(v),digits=3))
    end
end

println("\n=== IAIC SUMMARY (session 1, lower = better fit) ===")
for name in ["pit_m1", "pit_m2"]
    println(rpad(name,8), " s1=", round(results[name],digits=1))
end

println("\nDone.")
