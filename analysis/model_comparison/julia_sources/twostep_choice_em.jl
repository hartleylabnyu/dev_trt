# Choice-only two-step models fitted by expectation maximization.
# TS-fixlam ties the forgetting rate to the learning rate.
# TS-MF fixes the model-based inverse temperature to zero.
# TS-sumdiff expresses the first-step inverse temperatures as a sum and a relative weight.
# Input choices and rewards are coded as 0/1, and second-step states as 1/2.

using DataFrames, CSV, SpecialFunctions, LogExpFunctions, Optim, ADTypes, ForwardDiff
using Statistics, LinearAlgebra, Distributions
using EM

phi(x) = 0.5 + 0.5 * erf(x / sqrt(2))
normpdf(x) = exp(-x^2 / 2) / sqrt(2 * pi)

# ---- shared RL core, parameterized by a function that returns (beta1m,beta1t) ----
function ts_lik_core(params, data, get_betas::Function)
    beta1m, beta1t, beta2, betac, alpha1 = get_betas(params)
    T = typeof(params[1])
    qt1 = zeros(T, 2)
    qt2 = zeros(T, 2, 2)
    tcounts = zeros(Int, 2, 2)
    pc = zero(T)
    lik = 0.0
    c1::Vector{Int} = data.c1; c2::Vector{Int} = data.c2
    st::Vector{Int} = data.st; r::Vector{Int} = data.r

    for n = 1:length(c1)
        S2 = st[n]; A1c = c1[n]; A2c = c2[n]; Rw = r[n]
        A1i = A1c + 1; A2i = A2c + 1
        ns = 3 - S2
        common = (tcounts[1,1] + tcounts[2,2] - tcounts[1,2] - tcounts[2,1]) > 0

        qm1 = common ? max(qt2[1,1], qt2[1,2]) : max(qt2[2,1], qt2[2,2])
        qm2 = common ? max(qt2[2,1], qt2[2,2]) : max(qt2[1,1], qt2[1,2])

        mu1 = beta1m*(qm2 - qm1) + beta1t*(qt1[2]-qt1[1]) + betac*pc
        lik += A1c*mu1 - logsumexp([0.0, mu1])

        pc = 2*A1c - 1
        tcounts[A1i, S2] += 1

        mu2 = beta2*(qt2[S2,2]-qt2[S2,1])
        lik += A2c*mu2 - logsumexp([0.0, mu2])

        nc1 = 3 - A1i; nc2 = 3 - A2i
        qt1[A1i]     = qt1[A1i]*(1-alpha1) + alpha1*Rw
        qt2[S2,A2i]  = qt2[S2,A2i]*(1-alpha1) + alpha1*Rw
        qt1[nc1]    *= (1-alpha1)
        qt2[S2,nc2] *= (1-alpha1)
        qt2[ns,1]   *= (1-alpha1)
        qt2[ns,2]   *= (1-alpha1)
    end
    return -lik
end

function ts_fixlam_lik(params, data)
    ts_lik_core(params, data, p -> (exp(p[2]), exp(p[3]), exp(p[4]), p[5], phi(p[1])))
end

function ts_mf_lik(params, data)
    # beta1m fixed at 0 (no model-based term); params = [alpha1, beta1t, beta2, betac]
    ts_lik_core(params, data, p -> (0.0, exp(p[2]), exp(p[3]), p[4], phi(p[1])))
end

function ts_sumdiff_lik(params, data)
    # params = [alpha1, beta_sum(log), beta_diff(logit), beta2(log), betac]
    ts_lik_core(params, data, p -> begin
        bsum = exp(p[2]); bdiff = phi(p[3])
        (bsum*bdiff, bsum*(1-bdiff), exp(p[4]), p[5], phi(p[1]))
    end)
end

registry = Dict(
    "ts_mf"      => (ts_mf_lik,      4, [("alpha1",:phi),("beta1t",:pos),("beta2",:pos),("betac",:lin)]),
    "ts_fixlam"  => (ts_fixlam_lik,  5, [("alpha1",:phi),("beta1m",:pos),("beta1t",:pos),("beta2",:pos),("betac",:lin)]),
    "ts_sumdiff" => (ts_sumdiff_lik, 5, [("alpha1",:phi),("beta_sum",:pos),("beta_diff",:phi),("beta2",:pos),("betac",:lin)]),
)
STARTBETAS = Dict(
    "ts_mf"      => reshape([0.0, 0.7, 1.0, 0.0], 1, 4),
    "ts_fixlam"  => reshape([0.0, 1.0, 0.7, 1.0, 0.0], 1, 5),
    "ts_sumdiff" => reshape([0.0, 1.2, 0.0, 1.0, 0.0], 1, 5),
)

full = false; emtol = 1e-3

function fit_and_extract(likfun, nparam, pinfo, startbetas, data, subjects, tag)
    X = ones(length(subjects))
    model = EMModel(data, subjects, X, likfun)
    fit = em(model; startbetas=startbetas, startsigma=ones(nparam), emtol=emtol, full=full, maxiter=1000)
    iaic_val = iaic(fit)
    println("IAIC_RESULT $tag $iaic_val")
    df = DataFrame(subject=subjects)
    for (j,(pname,tr)) in enumerate(pinfo)
        m = zeros(length(subjects)); se = zeros(length(subjects))
        for i in 1:length(subjects)
            x = fit.x[i,j]; hii = fit.h[j,j,i]
            se_raw = hii >= 0 ? sqrt(hii) : NaN
            if tr==:phi; m[i]=phi(x); se[i]=normpdf(x)*se_raw
            elseif tr==:pos; m[i]=exp(x); se[i]=exp(x)*se_raw
            elseif tr==:lin; m[i]=x; se[i]=se_raw
            end
        end
        df[!, Symbol(pname*"_mean")] = m
        df[!, Symbol(pname*"_se")] = se
    end
    return fit, df, iaic_val
end

if abspath(PROGRAM_FILE) == @__FILE__
    s1data = CSV.read("TwoStepDDM_Session1data.csv", DataFrame); s1data.sub = s1data.participant_id
    s2data = CSV.read("TwoStepDDM_Session2data.csv", DataFrame); s2data.sub = s2data.participant_id
    subjects = sort(intersect(unique(s1data.participant_id), unique(s2data.participant_id)))
    Nsubjects = length(subjects)
    println("Loaded $Nsubjects subjects present in both sessions")
    println("s1: $(nrow(s1data)) trials  s2: $(nrow(s2data)) trials")

    results = Dict()
    for name in ["ts_mf", "ts_fixlam", "ts_sumdiff"]
        likfun, nparam, pinfo = registry[name]
        sb = STARTBETAS[name]
        println("\n=== $name session 1 ===")
        fit1, df1, iaic1 = fit_and_extract(likfun, nparam, pinfo, sb, s1data, subjects, "$name s1")
        CSV.write("$(name)_s1_em.csv", df1)

        println("=== $name session 2 ===")
        fit2, df2, iaic2 = fit_and_extract(likfun, nparam, pinfo, sb, s2data, subjects, "$name s2")
        CSV.write("$(name)_s2_em.csv", df2)

        results[name] = (iaic1, iaic2)
        println("--- $name naive Pearson test-retest ---")
        for (pname,_) in pinfo
            r = cor(df1[!, Symbol(pname*"_mean")], df2[!, Symbol(pname*"_mean")])
            println(rpad(pname,10), " r=", round(r,digits=3))
        end
    end

    println("\n=== IAIC SUMMARY (lower = better fit) ===")
    for name in ["ts_mf", "ts_fixlam", "ts_sumdiff"]
        println(rpad(name,12), " s1=", round(results[name][1],digits=1), "  s2=", round(results[name][2],digits=1))
    end
    println("\nDone.")
end
