# Parameter recovery for ts_fixlam (choice-only canonical two-step model).
# Ground truth = real session-1 EM fit (ts_fixlam_s1_em.csv). Simulate a
# fresh choice/transition/reward sequence per subject, using that subject's
# TRUE trial count and the model's own generative process; refit via EM;
# correlate recovered vs true. Reward schedule: stationary p=0.5 per
# (state,action), same stationary-schedule simplification already validated
# in twostep_ddm_recovery.jl (see its "reward schedule" comment) -- reused
# here for consistency, not reinvented.

include("twostep_choice_em.jl")
using Random

true_df = CSV.read("ts_fixlam_s1_em.csv", DataFrame)
raw = CSV.read("TwoStepDDM_Session1data.csv", DataFrame)
ntrials_by_subj = combine(groupby(raw, :participant_id), nrow => :n)
rename!(ntrials_by_subj, :participant_id => :sub_id)
subjects = true_df.subject

rng = MersenneTwister(20260813)

function simulate_ts_fixlam(alpha1, beta1m, beta1t, beta2, betac, N, rng)
    qt1 = zeros(2); qt2 = zeros(2,2)
    tcounts = zeros(Int,2,2)
    pc = 0.0
    c1s = zeros(Int,N); c2s = zeros(Int,N); sts = zeros(Int,N); rs = zeros(Int,N)
    for n = 1:N
        common_state = (tcounts[1,1]+tcounts[2,2]-tcounts[1,2]-tcounts[2,1]) > 0
        qm1 = common_state ? max(qt2[1,1],qt2[1,2]) : max(qt2[2,1],qt2[2,2])
        qm2 = common_state ? max(qt2[2,1],qt2[2,2]) : max(qt2[1,1],qt2[1,2])
        mu1 = beta1m*(qm2-qm1) + beta1t*(qt1[2]-qt1[1]) + betac*pc
        p1 = 1/(1+exp(-mu1))
        A1c = rand(rng) < p1 ? 1 : 0

        is_common = rand(rng) < 0.7
        S2 = ((A1c==1) == is_common) ? 1 : 2
        A1i = A1c+1; ns = 3-S2

        mu2 = beta2*(qt2[S2,2]-qt2[S2,1])
        p2 = 1/(1+exp(-mu2))
        A2c = rand(rng) < p2 ? 1 : 0
        A2i = A2c+1

        Rw = rand(rng) < 0.5 ? 1 : 0

        c1s[n]=A1c; c2s[n]=A2c; sts[n]=S2; rs[n]=Rw
        pc = 2*A1c-1
        tcounts[A1i,S2] += 1
        nc1 = 3-A1i; nc2 = 3-A2i
        qt1[A1i]     = qt1[A1i]*(1-alpha1) + alpha1*Rw
        qt2[S2,A2i]  = qt2[S2,A2i]*(1-alpha1) + alpha1*Rw
        qt1[nc1]    *= (1-alpha1)
        qt2[S2,nc2] *= (1-alpha1)
        qt2[ns,1]   *= (1-alpha1)
        qt2[ns,2]   *= (1-alpha1)
    end
    return c1s, c2s, sts, rs
end

rows = DataFrame(sub=Int[], c1=Int[], c2=Int[], st=Int[], r=Int[])
for row in eachrow(true_df)
    sub = row.subject
    n = ntrials_by_subj[ntrials_by_subj.sub_id .== sub, :n][1]
    c1s, c2s, sts, rs = simulate_ts_fixlam(row.alpha1_mean, row.beta1m_mean, row.beta1t_mean,
                                             row.beta2_mean, row.betac_mean, n, rng)
    append!(rows, DataFrame(sub=fill(sub, n), c1=c1s, c2=c2s, st=sts, r=rs))
end
synth = rows
println("real  go1-rate=", round(mean(raw.c1), digits=3))
println("sim   go1-rate=", round(mean(synth.c1), digits=3))

X = ones(length(subjects))
model = EMModel(synth, subjects, X, ts_fixlam_lik)
fit = em(model; startbetas=STARTBETAS["ts_fixlam"], startsigma=ones(5), emtol=1e-3, full=false, maxiter=1000)
pinfo = registry["ts_fixlam"][3]
df = DataFrame(subject=subjects)
for (j,(pname,tr)) in enumerate(pinfo)
    m = zeros(length(subjects))
    for i in 1:length(subjects)
        x = fit.x[i,j]
        if tr==:phi; m[i]=phi(x)
        elseif tr==:pos; m[i]=exp(x)
        elseif tr==:lin; m[i]=x
        end
    end
    df[!, Symbol(pname*"_recovered")] = m
end

println("\n=== ts_fixlam recovery (Pearson r, true vs recovered) ===")
for (pname,_) in pinfo
    truev = true_df[!, Symbol(pname*"_mean")]
    recv = df[!, Symbol(pname*"_recovered")]
    r = cor(truev, recv)
    println(rpad(pname,10), " r=", round(r, digits=3))
end
CSV.write("ts_fixlam_recovery.csv", innerjoin(true_df, df, on=:subject))
println("\nDone.")
