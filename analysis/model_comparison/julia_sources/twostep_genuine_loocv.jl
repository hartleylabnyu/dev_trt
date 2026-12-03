# Genuine leave-one-subject-out CV for the two-step choice-only ladder
# (TS-MF, TS-fixlam, TS-freelam, TS-splitrate; session 1), matching RISK's
# "genuine leave-one-subject-out CV" methodology exactly (EM.jl's loocv():
# warm-started EM refit per held-out subject, Laplace-marginalized held-out
# predictive likelihood) so the two-step comparison uses the same currency
# as the RISK task's model-comparison slide, not iAIC.

include("twostep_extended_em.jl")
using EM: loocv

s1data = CSV.read("TwoStepDDM_Session1data.csv", DataFrame); s1data.sub = s1data.participant_id
subjects = sort(unique(s1data.participant_id))
Nsubjects = length(subjects)
println("N subjects = $Nsubjects")

MODELS = ["ts_mf", "ts_fixlam", "ts_freelam", "ts_splitrate"]
results = Dict{String,Vector{Float64}}()

for name in MODELS
    likfun, nparam, pinfo = registry[name]
    sb = STARTBETAS[name]
    println("\n=== $name: full-sample fit ===")
    X = ones(Nsubjects)
    model = EMModel(s1data, subjects, X, likfun)
    fit = em(model; startbetas=sb, startsigma=ones(nparam), emtol=1e-3, full=false, maxiter=1000)
    println("full-sample iaic = ", iaic(fit))

    println("=== $name: genuine LOSO-CV ($Nsubjects held-out refits) ===")
    t = @elapsed liks = loocv(fit; emtol=1e-3, full=false, maxiter=100)
    n_nan = sum(isnan.(liks))
    total = sum(filter(!isnan, liks))
    println("\n$name: total held-out log-lik = $(round(total,digits=1))  ($(Nsubjects-n_nan)/$Nsubjects subjects, $(n_nan) failed)  [$(round(t,digits=1))s]")
    results[name] = liks
    CSV.write("$(name)_loocv_s1.csv", DataFrame(subject=subjects, heldout_loglik=liks))
end

println("\n=== GENUINE LOSO-CV SUMMARY (higher = better generalization) ===")
for name in MODELS
    liks = results[name]
    total = sum(filter(!isnan, liks))
    println(rpad(name,14), " total held-out log-lik = ", round(total,digits=1))
end
println("\nDone.")
