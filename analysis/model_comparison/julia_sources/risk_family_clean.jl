# Valence asymmetry task: full model family on the CLEANED Session 1 data (159 participants x 240 trials).  EM/Laplace fit (EM.jl), leave-one-subject-out CV, parameter recovery
# (simulate from each participant's fitted values on their real card/outcome sequence, refit).
# One generic likelihood: rate rule = :one | :rew (rewarded/unrewarded) | :conf (confirm/disconfirm) | :four
# (choice x outcome); q0 free or fixed at .5; optional choice kernel (previous choice on the same card).
# b1 = 10x, b2 = 5x, rates and q0 = Phi(x).  Every model is fitted from several starts; the best iAIC is kept
# (the confirm/disconfirm likelihood has a known cold-start local optimum).
using DataFrames, CSV, SpecialFunctions, LogExpFunctions, Optim, ADTypes, ForwardDiff
using Statistics, LinearAlgebra, Distributions, Random
using EM
phi(x) = 0.5 + 0.5 * erf(x / sqrt(2)); normpdf(x) = exp(-x^2 / 2) / sqrt(2 * pi)
function add_prev!(df)
    prev = zeros(Int, nrow(df))
    for g in groupby(df, [:sub, :bandit])
        last = 0
        for i in parentindices(g)[1]; prev[i] = last; last = df.choice[i] == 1 ? 1 : -1; end
    end
    df.prev = prev; return df
end
d1 = CSV.read("risk_s1_clean.csv", DataFrame); d1.sub = d1.subject; add_prev!(d1)
subjects = sort(unique(d1.subject)); N = length(subjects); X = ones(N)
println("$N subjects, $(nrow(d1)) trials, threads=$(Threads.nthreads())")

nrates(rule) = rule == :one ? 1 : rule == :four ? 4 : 2
@inline function rate(rule, a, y, r)
    rule == :one  && return a[1]
    rule == :rew  && return r == 1 ? a[1] : a[2]
    rule == :conf && return ((y == 1 && r == 1) || (y == 0 && r == 0)) ? a[1] : a[2]
    return y == 1 ? (r == 1 ? a[1] : a[2]) : (r == 1 ? a[3] : a[4])
end
function makelik(rule, q0free, kernel)
    nr = nrates(rule)
    function lik(p, d)
        b1 = 10*p[1]; j = 2
        b2 = kernel ? 5*p[2] : zero(p[1]); kernel && (j = 3)
        a = [phi(p[j+i-1]) for i in 1:nr]
        q0 = q0free ? phi(p[j+nr]) : oftype(p[1], 0.5)
        Q = zeros(typeof(p[1]), 15) .+ q0; ll = 0.0
        for t = 1:length(d.choice)
            k = d.bandit[t]; mu = b1*(Q[k]-0.5) + b2*d.prev[t]
            ll += d.choice[t]*mu - logsumexp([0.0, mu])
            Q[k] += rate(rule, a, d.choice[t], d.points[t]) * (d.points[t] - Q[k])
        end
        return -ll
    end
    return lik
end
function pinfo(rule, q0free, kernel)
    v = [("b1", :b1)]; kernel && push!(v, ("b2", :b2))
    names = rule == :one ? ["a1"] : rule == :rew ? ["a_rew", "a_norew"] : rule == :conf ? ["a_conf", "a_disc"] : ["a1", "a2", "a3", "a4"]
    for n in names; push!(v, (n, :phi)); end
    q0free && push!(v, ("q0", :phi)); return v
end
#        name    rule   q0     kernel
specs = [("m1",  :one,  false, false), ("m2", :rew,  false, false), ("m3", :rew,  true, false),
         ("m6",  :four, false, false), ("m7", :conf, false, false), ("m8", :four, true, false),
         ("m9",  :conf, true,  false), ("m4", :rew,  true,  true),  ("m5", :four, true, true), ("m9k", :conf, true, true)]
tf(tr, x) = tr == :b1 ? 10*x : tr == :b2 ? 5*x : phi(x)
dtf(tr, x) = tr == :b1 ? 10.0 : tr == :b2 ? 5.0 : normpdf(x)
function starts(pi)
    n = length(pi); s1 = zeros(1, n); s2 = zeros(1, n)
    for (j, (pn, tr)) in enumerate(pi)
        s2[j] = tr == :b1 ? 0.65 : tr == :b2 ? 0.03 : pn == "q0" ? 0.15 : (pn in ("a_conf", "a1", "a_rew") ? -0.7 : -1.3)
    end
    return [s1, s2]
end
function fitbest(lik, pi, d)
    best = nothing; bi = Inf
    for (s, sb) in enumerate(starts(pi))
        f = em(EMModel(d, subjects, X, lik); startbetas=sb, startsigma=ones(length(pi)), emtol=1e-3, full=false, maxiter=1000)
        ia = iaic(f); println("   start $s: iaic = $(round(ia, digits=1))")
        if ia < bi; bi = ia; best = f; end
    end
    return best, bi
end
function table(pi, f)
    df = DataFrame(subject=subjects)
    for (j, (pn, tr)) in enumerate(pi)
        df[!, Symbol(pn*"_mean")] = [tf(tr, f.x[i,j]) for i in 1:N]
        df[!, Symbol(pn*"_se")] = [dtf(tr, f.x[i,j]) * (f.h[j,j,i] >= 0 ? sqrt(f.h[j,j,i]) : NaN) for i in 1:N]
    end
    return df
end
fits = Dict(); res = DataFrame(model=String[], iaic=Float64[])
for (name, rule, q0free, kernel) in specs
    println("\n=== fit $name ==="); lik = makelik(rule, q0free, kernel); pi = pinfo(rule, q0free, kernel)
    f, ia = fitbest(lik, pi, d1); fits[name] = f; push!(res, (name, ia))
    CSV.write("$(name)_s1_em.csv", table(pi, f)); CSV.write("iaic.csv", res); flush(stdout)
end
rng = MersenneTwister(20261116)
for (name, rule, q0free, kernel) in specs
    println("\n=== recovery $name ==="); lik = makelik(rule, q0free, kernel); pi = pinfo(rule, q0free, kernel)
    truth = CSV.read("$(name)_s1_em.csv", DataFrame); rn = [p[1] for p in pi if p[2] == :phi && p[1] != "q0"]
    sim = DataFrame(sub=Int[], subject=Int[], bandit=Int[], choice=Int[], points=Int[])
    for row in eachrow(truth)
        sd = d1[d1.sub .== row.subject, :]; q0 = q0free ? row.q0_mean : 0.5; Q = zeros(15) .+ q0; lastc = zeros(Int, 15); ch = zeros(Int, nrow(sd))
        a = [row[Symbol(n*"_mean")] for n in rn]; b2 = kernel ? row.b2_mean : 0.0
        for t = 1:nrow(sd)
            k = sd.bandit[t]; mu = row.b1_mean*(Q[k]-0.5) + b2*lastc[k]
            y = rand(rng) < 1/(1+exp(-mu)) ? 1 : 0; ch[t] = y; r = sd.points[t]
            Q[k] += rate(rule, a, y, r) * (r - Q[k]); lastc[k] = y == 1 ? 1 : -1
        end
        append!(sim, DataFrame(sub=fill(row.subject, nrow(sd)), subject=fill(row.subject, nrow(sd)), bandit=sd.bandit, choice=ch, points=sd.points))
    end
    add_prev!(sim); rf, _ = fitbest(lik, pi, sim); rec = table(pi, rf); out = copy(truth)
    for (pn, _) in pi
        out[!, Symbol(pn*"_recovered")] = rec[!, Symbol(pn*"_mean")]
        println(rpad(pn, 8), " r = ", round(cor(truth[!, Symbol(pn*"_mean")], rec[!, Symbol(pn*"_mean")]), digits=3))
    end
    CSV.write("$(name)_recovery.csv", out); flush(stdout)
end
for (name, _, _, _) in specs
    println("\n--- LOSO $name ---")
    @time l = loocv(fits[name]; emtol=1e-3, full=false)
    CSV.write("$(name)_loso_s1.csv", DataFrame(subject=subjects, negloglik=l))
    println("$name total held-out neg log-lik = ", round(sum(l), digits=1)); flush(stdout)
end
println("Done.")
