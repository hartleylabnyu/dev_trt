# Three targeted one-axis extensions of TS-fixlam (the canonical model from
# twostep_choice_em.jl), each changing exactly one structural choice so the
# iAIC comparison against TS-fixlam answers one clean question. Same EM
# codebase/conventions as twostep_choice_em.jl (reused via include), so all
# 5 models' iAIC values are directly comparable.
#
# TS-freelam: eligibility trace lambda is FREE instead of fixed at 1.
#   General (non-collapsed) update, restoring the qt2-then-correction form
#   that two_step_fixed_lambda_single_session.stan's own comments note
#   collapses to the simple "+alpha*Rw" form ONLY when lambda=1:
#     qt1[A1i] = qt1[A1i]*(1-alpha1) + alpha1*qt2_old + lambda*alpha1*(Rw-qt2_old)
#   qt2_old = qt2[S2,A2i] BEFORE this trial's stage-2 update (credit
#   assignment uses the value that was actually available at choice time).
#
# TS-splitrate: separate alpha1 (stage-1 update) vs alpha2 (stage-2 update),
#   instead of one shared alpha -- matches the Daw-classic (twostep_m1/m2)
#   family's own convention of two learning rates, ported into this
#   architecture rather than that family's separate codebase/decay style.
#
# TS-splitsens: NOT a literal port of twostep_m3.stan (that file's mechanism
#   bakes reward/nonreward directly into the value-update INCREMENT size,
#   conflating learning rate and sensitivity in a way this project's other
#   models don't do -- porting it verbatim would make its iAIC incomparable
#   in spirit, not just in number). Instead: a sign-dependent (rectified)
#   split of beta1m/beta1t -- one weight when that channel's value
#   difference favors go (qdiff>0), another when it favors no-go (qdiff<0).
#   Tests the same underlying question (is stage-1 sensitivity valence-
#   asymmetric) via a construct consistent with this codebase's existing
#   temperature-style architecture.

include("twostep_choice_em.jl")

function ts_freelam_lik(params, data)
    alpha1 = phi(params[1]); lambda = phi(params[2])
    beta1m = exp(params[3]); beta1t = exp(params[4]); beta2 = exp(params[5]); betac = params[6]
    T = typeof(params[1])
    qt1 = zeros(T, 2); qt2 = zeros(T, 2, 2)
    tcounts = zeros(Int, 2, 2); pc = zero(T)
    lik = 0.0
    c1::Vector{Int} = data.c1; c2::Vector{Int} = data.c2
    st::Vector{Int} = data.st; r::Vector{Int} = data.r
    for n = 1:length(c1)
        S2 = st[n]; A1c = c1[n]; A2c = c2[n]; Rw = r[n]
        A1i = A1c + 1; A2i = A2c + 1; ns = 3 - S2
        common = (tcounts[1,1] + tcounts[2,2] - tcounts[1,2] - tcounts[2,1]) > 0
        qm1 = common ? max(qt2[1,1], qt2[1,2]) : max(qt2[2,1], qt2[2,2])
        qm2 = common ? max(qt2[2,1], qt2[2,2]) : max(qt2[1,1], qt2[1,2])
        mu1 = beta1m*(qm2 - qm1) + beta1t*(qt1[2]-qt1[1]) + betac*pc
        lik += A1c*mu1 - logsumexp([0.0, mu1])
        pc = 2*A1c - 1; tcounts[A1i, S2] += 1
        mu2 = beta2*(qt2[S2,2]-qt2[S2,1])
        lik += A2c*mu2 - logsumexp([0.0, mu2])

        qt2_old = qt2[S2, A2i]                      # value available at choice time
        nc1 = 3 - A1i; nc2 = 3 - A2i
        qt1[A1i] = qt1[A1i]*(1-alpha1) + alpha1*qt2_old + lambda*alpha1*(Rw - qt2_old)
        qt2[S2,A2i]  = qt2[S2,A2i]*(1-alpha1) + alpha1*Rw
        qt1[nc1]    *= (1-alpha1)
        qt2[S2,nc2] *= (1-alpha1)
        qt2[ns,1]   *= (1-alpha1)
        qt2[ns,2]   *= (1-alpha1)
    end
    return -lik
end

function ts_splitrate_lik(params, data)
    alpha1 = phi(params[1]); alpha2 = phi(params[2])
    beta1m = exp(params[3]); beta1t = exp(params[4]); beta2 = exp(params[5]); betac = params[6]
    T = typeof(params[1])
    qt1 = zeros(T, 2); qt2 = zeros(T, 2, 2)
    tcounts = zeros(Int, 2, 2); pc = zero(T)
    lik = 0.0
    c1::Vector{Int} = data.c1; c2::Vector{Int} = data.c2
    st::Vector{Int} = data.st; r::Vector{Int} = data.r
    for n = 1:length(c1)
        S2 = st[n]; A1c = c1[n]; A2c = c2[n]; Rw = r[n]
        A1i = A1c + 1; A2i = A2c + 1; ns = 3 - S2
        common = (tcounts[1,1] + tcounts[2,2] - tcounts[1,2] - tcounts[2,1]) > 0
        qm1 = common ? max(qt2[1,1], qt2[1,2]) : max(qt2[2,1], qt2[2,2])
        qm2 = common ? max(qt2[2,1], qt2[2,2]) : max(qt2[1,1], qt2[1,2])
        mu1 = beta1m*(qm2 - qm1) + beta1t*(qt1[2]-qt1[1]) + betac*pc
        lik += A1c*mu1 - logsumexp([0.0, mu1])
        pc = 2*A1c - 1; tcounts[A1i, S2] += 1
        mu2 = beta2*(qt2[S2,2]-qt2[S2,1])
        lik += A2c*mu2 - logsumexp([0.0, mu2])

        nc1 = 3 - A1i; nc2 = 3 - A2i
        qt1[A1i]     = qt1[A1i]*(1-alpha1) + alpha1*Rw       # stage-1 rate
        qt2[S2,A2i]  = qt2[S2,A2i]*(1-alpha2) + alpha2*Rw    # stage-2 rate
        qt1[nc1]    *= (1-alpha1)
        qt2[S2,nc2] *= (1-alpha2)
        qt2[ns,1]   *= (1-alpha2)
        qt2[ns,2]   *= (1-alpha2)
    end
    return -lik
end

function ts_splitsens_lik(params, data)
    alpha1 = phi(params[1])
    beta1m_pos = exp(params[2]); beta1m_neg = exp(params[3])
    beta1t_pos = exp(params[4]); beta1t_neg = exp(params[5])
    beta2 = exp(params[6]); betac = params[7]
    T = typeof(params[1])
    qt1 = zeros(T, 2); qt2 = zeros(T, 2, 2)
    tcounts = zeros(Int, 2, 2); pc = zero(T)
    lik = 0.0
    c1::Vector{Int} = data.c1; c2::Vector{Int} = data.c2
    st::Vector{Int} = data.st; r::Vector{Int} = data.r
    for n = 1:length(c1)
        S2 = st[n]; A1c = c1[n]; A2c = c2[n]; Rw = r[n]
        A1i = A1c + 1; A2i = A2c + 1; ns = 3 - S2
        common = (tcounts[1,1] + tcounts[2,2] - tcounts[1,2] - tcounts[2,1]) > 0
        qm1 = common ? max(qt2[1,1], qt2[1,2]) : max(qt2[2,1], qt2[2,2])
        qm2 = common ? max(qt2[2,1], qt2[2,2]) : max(qt2[1,1], qt2[1,2])
        dm = qm2 - qm1; dt = qt1[2] - qt1[1]
        bm = dm >= 0 ? beta1m_pos : beta1m_neg
        bt = dt >= 0 ? beta1t_pos : beta1t_neg
        mu1 = bm*dm + bt*dt + betac*pc
        lik += A1c*mu1 - logsumexp([0.0, mu1])
        pc = 2*A1c - 1; tcounts[A1i, S2] += 1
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

registry["ts_freelam"]   = (ts_freelam_lik, 6, [("alpha1",:phi),("lambda",:phi),("beta1m",:pos),("beta1t",:pos),("beta2",:pos),("betac",:lin)])
registry["ts_splitrate"] = (ts_splitrate_lik, 6, [("alpha1",:phi),("alpha2",:phi),("beta1m",:pos),("beta1t",:pos),("beta2",:pos),("betac",:lin)])
registry["ts_splitsens"] = (ts_splitsens_lik, 7, [("alpha1",:phi),("beta1m_pos",:pos),("beta1m_neg",:pos),("beta1t_pos",:pos),("beta1t_neg",:pos),("beta2",:pos),("betac",:lin)])
STARTBETAS["ts_freelam"]   = reshape([0.0, 1.0, 1.0, 0.7, 1.0, 0.0], 1, 6)
STARTBETAS["ts_splitrate"] = reshape([0.0, 0.0, 1.0, 0.7, 1.0, 0.0], 1, 6)
STARTBETAS["ts_splitsens"] = reshape([0.0, 1.0, 1.0, 0.7, 0.7, 1.0, 0.0], 1, 7)

if abspath(PROGRAM_FILE) == @__FILE__
    s1data = CSV.read("TwoStepDDM_Session1data.csv", DataFrame); s1data.sub = s1data.participant_id
    s2data = CSV.read("TwoStepDDM_Session2data.csv", DataFrame); s2data.sub = s2data.participant_id
    subjects = sort(intersect(unique(s1data.participant_id), unique(s2data.participant_id)))
    Nsubjects = length(subjects)
    println("Loaded $Nsubjects subjects present in both sessions")

    results = Dict()
    for name in ["ts_freelam", "ts_splitrate", "ts_splitsens"]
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
            println(rpad(pname,12), " r=", round(r,digits=3))
        end
    end

    println("\n=== IAIC SUMMARY (lower = better fit) ===")
    println(rpad("ts_fixlam",14), " s1=23166.6  s2=19742.2   (from last night, for reference)")
    for name in ["ts_freelam", "ts_splitrate", "ts_splitsens"]
        println(rpad(name,14), " s1=", round(results[name][1],digits=1), "  s2=", round(results[name][2],digits=1))
    end
    println("\nDone.")
end
