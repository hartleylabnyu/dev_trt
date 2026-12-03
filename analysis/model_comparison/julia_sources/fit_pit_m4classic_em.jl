# PIT "M4 classic" via EM/Laplace: uncoupled Q (same mechanism as
# fit_pit_family_em.jl's M3/M5/M6 -- Q[subject,stimulus,2], only the chosen
# action's slot updates, both init 0.5, binary R), valence-split temperature
# (b1/b2, matching M6) but a SINGLE shared learning rate (a1, matching M3/M5's
# single-rate convention) -- the natural uncoupled analogue of pit_m4_coupled,
# which only exists as a coupled-Qgo model in this project.
#
# Re-fits M3/M5/M6 alongside it (identical likelihoods to
# fit_pit_family_em.jl) so all four iaic values come from the same run/tol/
# seed, for a fair four-way EM-based model-fit comparison.

using DataFrames, CSV, SpecialFunctions, LogExpFunctions, Optim, ADTypes, ForwardDiff
using Statistics, LinearAlgebra, Distributions
using EM

s = CSV.read("PIT_subjects.csv", DataFrame)
s1data = CSV.read("PIT_Session1data.csv", DataFrame); s1data.sub = s1data.subject
s2data = CSV.read("PIT_Session2data.csv", DataFrame); s2data.sub = s2data.subject
subjects = s.subject
Nsubjects = length(subjects)
println("Loaded $Nsubjects subjects, $(nrow(s1data)) s1 trials, $(nrow(s2data)) s2 trials")

phi(x) = 0.5 + 0.5 * erf(x / sqrt(2))
normpdf(x) = exp(-x^2 / 2) / sqrt(2 * pi)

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

# M4 classic: split temperature (b1/b2, like M6), split bias (b3/b4), but a
# SINGLE shared learning rate (a1, like M3/M5) -- 5 params total.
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
    "pit_m3" => (pit_m3_lik, 4, [("b1",:b1),("b3",:b5),("b4",:b5),("a1",:phi)]),
    "pit_m5" => (pit_m5_lik, 5, [("b1",:b1),("b3",:b5),("b4",:b5),("a1",:phi),("a2",:phi)]),
    "pit_m6" => (pit_m6_lik, 6, [("b1",:b1),("b2",:b1),("b3",:b5),("b4",:b5),("a1",:phi),("a2",:phi)]),
    "pit_m4_classic" => (pit_m4_classic_lik, 5, [("b1",:b1),("b2",:b1),("b3",:b5),("b4",:b5),("a1",:phi)]),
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
for name in ["pit_m3", "pit_m5", "pit_m6", "pit_m4_classic"]
    likfun, nparam, pinfo = registry[name]
    println("\n=== $name session 1 ===")
    fit1, df1, iaic1 = fit_and_extract(likfun, nparam, pinfo, s1data, "$name s1")
    CSV.write("$(name)_s1_em_v2.csv", df1)

    println("=== $name session 2 ===")
    fit2, df2, iaic2 = fit_and_extract(likfun, nparam, pinfo, s2data, "$name s2")
    CSV.write("$(name)_s2_em_v2.csv", df2)

    results[name] = (iaic1, iaic2)

    println("--- $name naive Pearson test-retest ---")
    for (pname,_) in pinfo
        r = cor(df1[!, Symbol(pname*"_mean")], df2[!, Symbol(pname*"_mean")])
        println(rpad(pname,8), " r=", round(r,digits=3))
    end
end

println("\n=== IAIC SUMMARY (lower = better fit) ===")
for name in ["pit_m3", "pit_m5", "pit_m6", "pit_m4_classic"]
    println(rpad(name,16), " s1=", round(results[name][1],digits=1), "  s2=", round(results[name][2],digits=1))
end

println("\nDone.")
