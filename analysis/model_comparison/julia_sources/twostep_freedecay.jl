# Two-step selected model: free-forgetting (ts_freedecay; 6 params: alpha1, decay, beta1m, beta1t,
# beta2, betac). Same session-1 data (141 subjects, TwoStepDDM_Session1data.csv) and same EM pipeline
# as the TS-MF / TS-fixlam / TS-freelam / TS-splitrate comparison (twostep_genuine_loocv.jl), so the
# held-out negative log-lik is directly comparable (lower = better). Also runs parameter recovery
# (fitted values -> simulate -> refit) with the recipe of twostep_fixlam_recovery.jl.
include(joinpath(@__DIR__, "twostep_choice_em.jl"))
using Random
const SRC = @__DIR__

function ts_freedecay_lik(params, data)
    alpha1 = phi(params[1]); decay = phi(params[2])
    beta1m = exp(params[3]); beta1t = exp(params[4]); beta2 = exp(params[5]); betac = params[6]
    T = typeof(params[1])
    qt1 = zeros(T, 2); qt2 = zeros(T, 2, 2)
    tcounts = zeros(Int, 2, 2); pc = zero(T)
    lik = 0.0
    c1::Vector{Int} = data.c1; c2::Vector{Int} = data.c2
    st::Vector{Int} = data.st; r::Vector{Int} = data.r
    for n = 1:length(c1)
        S2 = st[n]; A1c = c1[n]; A2c = c2[n]; Rw = T(r[n])
        A1i = A1c + 1; A2i = A2c + 1; ns = 3 - S2
        common = (tcounts[1,1] + tcounts[2,2] - tcounts[1,2] - tcounts[2,1]) > 0
        qm1 = common ? max(qt2[1,1], qt2[1,2]) : max(qt2[2,1], qt2[2,2])
        qm2 = common ? max(qt2[2,1], qt2[2,2]) : max(qt2[1,1], qt2[1,2])
        mu1 = beta1m*(qm2 - qm1) + beta1t*(qt1[2] - qt1[1]) + betac*pc
        lik += A1c*mu1 - logsumexp([zero(T), mu1])
        pc = T(2*A1c - 1)
        tcounts[A1i, S2] += 1
        mu2 = beta2*(qt2[S2,2] - qt2[S2,1])
        lik += A2c*mu2 - logsumexp([zero(T), mu2])
        nc1 = 3 - A1i; nc2 = 3 - A2i
        qt1[A1i]     = qt1[A1i]*(1-alpha1) + alpha1*Rw
        qt2[S2,A2i]  = qt2[S2,A2i]*(1-alpha1) + alpha1*Rw
        qt1[nc1]    *= (1-decay)
        qt2[S2,nc2] *= (1-decay)
        qt2[ns,1]   *= (1-decay)
        qt2[ns,2]   *= (1-decay)
    end
    return -lik
end
pinfo = [("alpha1",:phi),("decay",:phi),("beta1m",:pos),("beta1t",:pos),("beta2",:pos),("betac",:lin)]
starts = [reshape([0.0, -1.0,  1.0, 0.7, 1.0, 0.0], 1, 6),
          reshape([0.0, -2.0, -1.0, 0.7, 1.0, 0.0], 1, 6),
          reshape([0.0,  0.0,  2.0, 0.7, 1.0, 0.0], 1, 6)]

s1data = CSV.read(joinpath(SRC, "TwoStepDDM_Session1data.csv"), DataFrame); s1data.sub = s1data.participant_id
subjects = sort(unique(s1data.participant_id)); Nsubjects = length(subjects)
println("N subjects = $Nsubjects, trials = $(nrow(s1data))")

best = nothing
for (k, sb) in enumerate(starts)
    println("\n=== freedecay full-sample start $k ===")
    fit, df, score = fit_and_extract(ts_freedecay_lik, 6, pinfo, sb, s1data, subjects, "freedecay start$k")
    if best === nothing || score < best.score
        global best = (fit=fit, df=df, score=score, start=k)
    end
    flush(stdout)
end
println("BEST_START $(best.start) iAIC $(best.score)")
CSV.write("ts_freedecay_s1_em.csv", best.df)

# ----------------------------------------------------------- recovery
rng = MersenneTwister(20261021)
raw = s1data
ntr = combine(groupby(raw, :participant_id), nrow => :n)
function simulate_freedecay(row, N, rng)
    alpha1 = row.alpha1_mean; decay = row.decay_mean
    qt1 = zeros(2); qt2 = zeros(2,2); tcounts = zeros(Int,2,2); pc = 0.0
    c1s = zeros(Int,N); c2s = zeros(Int,N); sts = zeros(Int,N); rs = zeros(Int,N)
    for n = 1:N
        common_state = (tcounts[1,1]+tcounts[2,2]-tcounts[1,2]-tcounts[2,1]) > 0
        qm1 = common_state ? max(qt2[1,1],qt2[1,2]) : max(qt2[2,1],qt2[2,2])
        qm2 = common_state ? max(qt2[2,1],qt2[2,2]) : max(qt2[1,1],qt2[1,2])
        mu1 = row.beta1m_mean*(qm2-qm1) + row.beta1t_mean*(qt1[2]-qt1[1]) + row.betac_mean*pc
        A1c = rand(rng) < 1/(1+exp(-mu1)) ? 1 : 0
        is_common = rand(rng) < 0.7
        S2 = ((A1c==1) == is_common) ? 1 : 2
        A1i = A1c+1; ns = 3-S2
        mu2 = row.beta2_mean*(qt2[S2,2]-qt2[S2,1])
        A2c = rand(rng) < 1/(1+exp(-mu2)) ? 1 : 0
        A2i = A2c+1
        Rw = rand(rng) < 0.5 ? 1 : 0
        c1s[n]=A1c; c2s[n]=A2c; sts[n]=S2; rs[n]=Rw
        pc = 2*A1c-1
        tcounts[A1i,S2] += 1
        nc1 = 3-A1i; nc2 = 3-A2i
        qt1[A1i]    = qt1[A1i]*(1-alpha1) + alpha1*Rw
        qt2[S2,A2i] = qt2[S2,A2i]*(1-alpha1) + alpha1*Rw
        qt1[nc1]   *= (1-decay)
        qt2[S2,nc2]*= (1-decay)
        qt2[ns,1]  *= (1-decay)
        qt2[ns,2]  *= (1-decay)
    end
    return c1s, c2s, sts, rs
end
rows = DataFrame(participant_id=Int[], sub=Int[], c1=Int[], c2=Int[], st=Int[], r=Int[])
for row in eachrow(best.df)
    n = ntr[ntr.participant_id .== row.subject, :n][1]
    c1s, c2s, sts, rs = simulate_freedecay(row, n, rng)
    append!(rows, DataFrame(participant_id=fill(row.subject,n), sub=fill(row.subject,n), c1=c1s, c2=c2s, st=sts, r=rs))
end
println("\nreal go1-rate=", round(mean(raw.c1), digits=3), "  sim go1-rate=", round(mean(rows.c1), digits=3))
rfit = em(EMModel(rows, subjects, ones(Nsubjects), ts_freedecay_lik); startbetas=starts[best.start], startsigma=ones(6), emtol=1e-3, full=false, maxiter=1000)
rec = DataFrame(subject=subjects)
for (j,(pn,tr)) in enumerate(pinfo)
    rec[!, Symbol(pn*"_recovered")] = [tr==:phi ? phi(rfit.x[i,j]) : tr==:pos ? exp(rfit.x[i,j]) : rfit.x[i,j] for i in 1:Nsubjects]
end
println("\n=== ts_freedecay recovery (Pearson r) ===")
for (pn,_) in pinfo
    println(rpad(pn,8), " r=", round(cor(best.df[!, Symbol(pn*"_mean")], rec[!, Symbol(pn*"_recovered")]), digits=3))
end
CSV.write("ts_freedecay_recovery.csv", innerjoin(best.df, rec, on=:subject))
flush(stdout)

# ----------------------------------------------------------- genuine LOSO-CV
println("\n=== genuine LOSO-CV ($Nsubjects held-out refits) ===")
t = @elapsed liks = loocv(best.fit; emtol=1e-3, full=false, maxiter=100)
n_nan = sum(isnan.(liks))
println("\nts_freedecay: total held-out NEG log-lik = $(round(sum(filter(!isnan, liks)), digits=1)) ($(n_nan) failed) [$(round(t, digits=1))s]")
CSV.write("ts_freedecay_loocv_s1.csv", DataFrame(subject=subjects, heldout_negloglik=liks))
println("Done.")
