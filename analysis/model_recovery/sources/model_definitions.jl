module ModelIdentifiability

using CSV, DataFrames, Distributions, ForwardDiff, LinearAlgebra, LogExpFunctions
using Optim, Random, SpecialFunctions, Statistics
using ADTypes: AutoForwardDiff

const ROOT = normpath(joinpath(@__DIR__, "../../.."))
const RISK_DIR = joinpath(ROOT, "figureS7/risk_family_clean")
const SOURCE = joinpath(ROOT, "model_inputs")
const RUNS = joinpath(ROOT, "model_selection_summary/runs")
const PHI = x -> 0.5 + 0.5 * erf(x / sqrt(2))
const SIGMOID = x -> inv(1 + exp(-x))

struct Spec
    task::String
    name::String
    params::Vector{String}
    transforms::Vector{Symbol}
    likelihood::Function
    starts::Vector{Float64}
    startbank::Vector{Vector{Float64}}
    fit_path::String
end

function softmax_logit(y, mu)
    y * mu - logsumexp([zero(mu), mu])
end

function risk_likelihood(rule, qfree, p, d)
    b = 10p[1]; j = 2
    q0 = qfree ? PHI(p[end]) : oftype(p[1], 0.5)
    nr = rule == :one ? 1 : rule == :four ? 4 : 2
    a = PHI.(p[j:j+nr-1]); q = fill(q0, 15); ll = zero(eltype(p))
    for t in 1:nrow(d)
        k = Int(d.bandit[t]); y = Int(d.choice[t]); r = Int(d.points[t])
        ll += softmax_logit(y, b * (q[k] - 0.5))
        eta = rule == :one ? a[1] : rule == :rew ? (r == 1 ? a[1] : a[2]) :
              rule == :conf ? (y == r ? a[1] : a[2]) : y == 1 ? (r == 1 ? a[1] : a[2]) : (r == 1 ? a[3] : a[4])
        q[k] += eta * (r - q[k])
    end
    -ll
end

function pit_likelihood(model, p, d)
    b1 = 10p[1]; b2 = model in ("M4", "M6") ? 10p[2] : b1
    if model == "M1"; b3=0.; b4=0.; a1=PHI(p[2]); a2=a1
    elseif model == "M2"; b3=5p[2]; b4=b3; a1=PHI(p[3]); a2=a1
    elseif model == "M3"; b3=5p[2]; b4=5p[3]; a1=PHI(p[4]); a2=a1
    elseif model == "M4"; b3=5p[3]; b4=5p[4]; a1=PHI(p[5]); a2=a1
    elseif model == "M5"; b3=5p[2]; b4=5p[3]; a1=PHI(p[4]); a2=PHI(p[5])
    else; b3=5p[3]; b4=5p[4]; a1=PHI(p[5]); a2=PHI(p[6])
    end
    q = fill(oftype(p[1], 0.5), 20, 2); ll = zero(eltype(p))
    for t in 1:nrow(d)
        k=Int(d.K[t]); y=Int(d.Y[t]); r=Int(d.R[t]); v=Int(d.V[t])
        beta=v==1 ? b1 : b2; tau=v==1 ? b3 : b4; eta=v==1 ? a1 : a2
        ll += softmax_logit(y, beta*(q[k,2]-q[k,1])+tau)
        q[k,y+1] += eta*(r-q[k,y+1])
    end
    -ll
end

function ts_likelihood(model, p, d)
    if model=="TS-MF"; a=PHI(p[1]); decay=a; lam=0.; bm=0.; bt=exp(p[2]); b2=exp(p[3]); bc=p[4]; a2=a
    elseif model=="TS-fixlam"; a=PHI(p[1]); decay=a; lam=0.; bm=exp(p[2]); bt=exp(p[3]); b2=exp(p[4]); bc=p[5]; a2=a
    elseif model=="TS-freelam"; a=PHI(p[1]); decay=a; lam=PHI(p[2]); bm=exp(p[3]); bt=exp(p[4]); b2=exp(p[5]); bc=p[6]; a2=a
    elseif model=="TS-splitrate"; a=PHI(p[1]); a2=PHI(p[2]); decay=a; lam=0.; bm=exp(p[3]); bt=exp(p[4]); b2=exp(p[5]); bc=p[6]
    else; a=PHI(p[1]); decay=PHI(p[2]); lam=0.; bm=exp(p[3]); bt=exp(p[4]); b2=exp(p[5]); bc=p[6]; a2=a
    end
    qt1=zeros(eltype(p),2); qt2=zeros(eltype(p),2,2); tc=zeros(Int,2,2); pc=zero(eltype(p)); ll=zero(eltype(p))
    for t in 1:nrow(d)
        s2=Int(d.st[t]); c1=Int(d.c1[t]); c2=Int(d.c2[t]); rw=Int(d.r[t]); ns=3-s2
        common=(tc[1,1]+tc[2,2]-tc[1,2]-tc[2,1])>0
        qm1=common ? max(qt2[1,1],qt2[1,2]) : max(qt2[2,1],qt2[2,2])
        qm2=common ? max(qt2[2,1],qt2[2,2]) : max(qt2[1,1],qt2[1,2])
        ll += softmax_logit(c1,bm*(qm2-qm1)+bt*(qt1[2]-qt1[1])+bc*pc)
        pc=2c1-1; tc[c1+1,s2]+=1
        ll += softmax_logit(c2,b2*(qt2[s2,2]-qt2[s2,1]))
        a1i=c1+1; a2i=c2+1; nc1=3-a1i; nc2=3-a2i
        old=qt2[s2,a2i]
        qt1[a1i]=model=="TS-freelam" ? qt1[a1i]*(1-a)+a*old+lam*a*(rw-old) : qt1[a1i]*(1-a)+a*rw
        qt2[s2,a2i]=qt2[s2,a2i]*(1-a2)+a2*rw
        d2=model=="TS-splitrate" ? a2 : decay
        qt1[nc1]*=(1-decay); qt2[s2,nc2]*=(1-d2); qt2[ns,1]*=(1-d2); qt2[ns,2]*=(1-d2)
    end
    -ll
end

function specs()
    out=Spec[]
    riskfits=Dict(m=>joinpath(RISK_DIR,"$(m)_s1_em.csv") for m in ("m1","m2","m3","m6","m7","m8","m9"))
    riskdefs=[("m1",:one,false,["b1","a1"],[0.65,-0.7]),("m2",:rew,false,["b1","a_rew","a_norew"],[0.65,-0.7,-1.3]),
      ("m3",:rew,true,["b1","a_rew","a_norew","q0"],[0.65,-0.7,-1.3,0.15]),("m6",:four,false,["b1","a1","a2","a3","a4"],[0.65,-0.7,-1.3,-0.7,-1.3]),
      ("m7",:conf,false,["b1","a_conf","a_disc"],[0.65,-0.7,-1.3]),("m8",:four,true,["b1","a1","a2","a3","a4","q0"],[0.65,-0.7,-1.3,-0.7,-1.3,0.15]),
      ("m9",:conf,true,["b1","a_conf","a_disc","q0"],[0.65,-0.7,-1.3,0.15])]
    for (m,r,qfree,pars,start) in riskdefs
        l=(p,d)->risk_likelihood(r,qfree,p,d); tr=fill(:phi,length(pars)); tr[1]=:b10; qfree && (tr[end]=:phi)
        push!(out,Spec("risk",m,pars,tr,l,start,[zeros(length(start)),start],riskfits[m]))
    end
    pitpars=Dict("M1"=>["b1","a1"],"M2"=>["b1","tau","a1"],"M3"=>["b1","b3","b4","a1"],"M4"=>["b1","b2","b3","b4","a1"],"M5"=>["b1","b3","b4","a1","a2"],"M6"=>["b1","b2","b3","b4","a1","a2"])
    pitfits=Dict("M1"=>"pit_m1_s1_em.csv","M2"=>"pit_m2_s1_em.csv","M3"=>"pit_m3_s1_em_v2.csv","M4"=>"pit_m4_classic_s1_em_v2.csv","M5"=>"pit_m5_s1_em_v2.csv","M6"=>"pit_m6_s1_em_v2.csv")
    for m in ("M1","M2","M3","M4","M5","M6")
        pars=pitpars[m]; tr=map(n->n in ("b1","b2") ? :b10 : n in ("b3","b4","tau") ? :b5 : :phi,pars)
        fit=joinpath(SOURCE,pitfits[m]); start=zeros(length(pars)); push!(out,Spec("pit",m,pars,tr,(p,d)->pit_likelihood(m,p,d),start,[start],fit))
    end
    tspars=Dict("TS-MF"=>["alpha1","beta1t","beta2","betac"],"TS-fixlam"=>["alpha1","beta1m","beta1t","beta2","betac"],
      "TS-freelam"=>["alpha1","lambda","beta1m","beta1t","beta2","betac"],"TS-splitrate"=>["alpha1","alpha2","beta1m","beta1t","beta2","betac"],
      "TS-freedecay"=>["alpha1","decay","beta1m","beta1t","beta2","betac"])
    tsfit=Dict("TS-MF"=>"ts_mf_s1_em.csv","TS-fixlam"=>"ts_fixlam_s1_em.csv","TS-freelam"=>"ts_freelam_s1_em.csv","TS-splitrate"=>"ts_splitrate_s1_em.csv")
    for m in ("TS-MF","TS-fixlam","TS-freelam","TS-splitrate","TS-freedecay")
        pars=tspars[m]; tr=map(n->n in ("beta1m","beta1t","beta2") ? :pos : n=="betac" ? :lin : :phi,pars)
        fit=m=="TS-freedecay" ? joinpath(RUNS,"ts_freedecay_s1_em.csv") : joinpath(SOURCE,tsfit[m])
        start=zeros(length(pars))
        bank=m=="TS-MF" ? [[0.,0.7,1.,0.]] : m=="TS-fixlam" ? [[0.,1.,0.7,1.,0.]] :
             m=="TS-freelam" ? [[0.,1.,1.,0.7,1.,0.]] : m=="TS-splitrate" ? [[0.,0.,1.,0.7,1.,0.]] :
             [[0.,-1.,1.,0.7,1.,0.],[0.,-2.,-1.,0.7,1.,0.],[0.,0.,2.,0.7,1.,0.]]
        push!(out,Spec("twostep",m,pars,tr,(p,d)->ts_likelihood(m,p,d),start,bank,fit))
    end
    out
end

function load_task(task)
    if task=="risk"
        d=CSV.read(joinpath(RISK_DIR,"risk_s1_clean.csv"),DataFrame); d.sub=d.subject
    elseif task=="pit"
        d=CSV.read(joinpath(SOURCE,"PIT_Session1data.csv"),DataFrame); d.sub=d.subject
    else
        d=CSV.read(joinpath(@__DIR__,"twostep_design.csv"),DataFrame); d.sub=d.participant_id
    end
    d
end

function transformed(v, tr)
    tr==:phi ? PHI(v) : tr==:b10 ? 10v : tr==:b5 ? 5v : tr==:pos ? exp(v) : v
end
function parameter_row(spec, fit, subject)
    rows=fit[fit.subject .== subject,:]; nrow(rows)==1 || error("$(spec.name): expected one fit row for subject $subject, found $(nrow(rows))")
    r=rows[1,:]
    names=spec.task=="risk" && spec.name in ("m2","m3") ? ["b1","a_rew","a_norew",spec.name=="m3" ? "q0" : ""][1:length(spec.params)] : spec.params
    [Float64(r[Symbol(p*"_mean")]) for p in names]
end

function simulate(spec::Spec, fit::DataFrame, taskdata::DataFrame, seed::Integer)
    rng=MersenneTwister(seed); out=DataFrame()
    if spec.task=="risk"
        for (sid,g) in pairs(groupby(taskdata,:sub))
            p=parameter_row(spec,fit,g.sub[1]); b=p[1]; qfree=last(spec.params)=="q0"; q0=qfree ? p[end] : 0.5
            q=fill(q0,15); rows=copy(g); rows.choice=zeros(Int,nrow(g))
            for t in 1:nrow(g)
                k=Int(g.bandit[t]); y=rand(rng)<SIGMOID(b*(q[k]-0.5)); r=Int(g.points[t]); rows.choice[t]=y
                eta=spec.name=="m1" ? p[2] : spec.name in ("m2","m3") ? (r==1 ? p[2] : p[3]) :
                    spec.name in ("m7","m9") ? (y==r ? p[2] : p[3]) : y==1 ? (r==1 ? p[2] : p[3]) : (r==1 ? p[4] : p[5])
                q[k]+=eta*(r-q[k])
            end
            append!(out,rows)
        end
    elseif spec.task=="pit"
        for g in groupby(taskdata,:sub)
            subject=g.sub[1]; p=parameter_row(spec,fit,subject); m=spec.name
            correct=Dict(Int(g.K[t])=>Int(g.A[t]) for t in 1:nrow(g))
            q=fill(0.5,20,2); rows=copy(g); rows.Y=zeros(Int,nrow(g)); rows.R=zeros(Int,nrow(g))
            for t in 1:nrow(g)
                k=Int(g.K[t]); v=Int(g.V[t]); beta=m in ("M4","M6") ? (v==1 ? p[1] : p[2]) : p[1]
                tau=m=="M1" ? 0. : m=="M2" ? p[2] : m in ("M4","M6") ? (v==1 ? p[3] : p[4]) : (v==1 ? p[2] : p[3])
                y=rand(rng)<SIGMOID(beta*(q[k,2]-q[k,1])+tau); eta=m=="M1" ? p[2] : m=="M2" ? p[3] : m in ("M4","M3") ? p[end] : (v==1 ? p[end-1] : p[end])
                r=rand(rng)<(y==Int(g.A[t]) ? 0.8 : 0.2); rows.Y[t]=y; rows.R[t]=r; q[k,y+1]+=eta*(r-q[k,y+1])
            end
            append!(out,rows)
        end
    else
        for g in groupby(taskdata,:sub)
            p=parameter_row(spec,fit,g.sub[1]); n=nrow(g); rows=copy(g)
            rows.c1=zeros(Int,n); rows.c2=zeros(Int,n); rows.st=zeros(Int,n); rows.r=zeros(Int,n)
            # Saved fit CSVs contain transformed subject means, not latent optimizer coordinates.
            a=p[1]; decay=spec.name=="TS-freedecay" ? p[2] : a
            d2=spec.name=="TS-splitrate" ? p[2] : decay
            lam=spec.name=="TS-freelam" ? p[2] : 0.
            bm=spec.name=="TS-MF" ? 0. : p[spec.name=="TS-freedecay" ? 3 : spec.name in ("TS-freelam","TS-splitrate") ? 3 : 2]
            bt=p[spec.name=="TS-MF" ? 2 : spec.name=="TS-freedecay" ? 4 : spec.name in ("TS-freelam","TS-splitrate") ? 4 : 3]
            b2=p[spec.name=="TS-MF" ? 3 : spec.name=="TS-freedecay" ? 5 : spec.name in ("TS-freelam","TS-splitrate") ? 5 : 4]; bc=p[end]
            a2=spec.name=="TS-splitrate" ? p[2] : a
            red_first=rand(rng)<0.5; rows.red_planet_first_rocket=fill(red_first,n)
            qt1=zeros(2); qt2=zeros(2,2); tc=zeros(Int,2,2); pc=0.
            for t in 1:n
                common_hist=(tc[1,1]+tc[2,2]-tc[1,2]-tc[2,1])>0
                qm1=common_hist ? max(qt2[1,1],qt2[1,2]) : max(qt2[2,1],qt2[2,2])
                qm2=common_hist ? max(qt2[2,1],qt2[2,2]) : max(qt2[1,1],qt2[1,2])
                c1=Int(rand(rng)<SIGMOID(bm*(qm2-qm1)+bt*(qt1[2]-qt1[1])+bc*pc))
                common_trial=rand(rng)<0.7
                st=((c1==0 && common_trial)||(c1==1 && !common_trial)) ? 1 : 2
                c2=Int(rand(rng)<SIGMOID(b2*(qt2[st,2]-qt2[st,1])))
                rocket1=(c1==1)==(g.rocket_color_right[t]=="images/rocket1")
                physical_red=(rocket1==red_first)==common_trial; base=physical_red ? 0 : 2
                # Task shows alien 2/4 on the right and 1/3 on the left: right-key c2=1 selects column 0.
                reward_col=base+(1-c2); prob=Float64(g[t,Symbol("reward_p"*string(reward_col))])
                r=Int(rand(rng)<prob); ns=3-st; a1i=c1+1; a2i=c2+1; old=qt2[st,a2i]
                qt1[a1i]=spec.name=="TS-freelam" ? qt1[a1i]*(1-a)+a*old+lam*a*(r-old) : qt1[a1i]*(1-a)+a*r
                qt2[st,a2i]=qt2[st,a2i]*(1-a2)+a2*r
                qt1[3-a1i]*=(1-decay); qt2[st,3-a2i]*=(1-d2); qt2[ns,1]*=(1-d2); qt2[ns,2]*=(1-d2)
                pc=2c1-1; tc[a1i,st]+=1; rows.c1[t]=c1; rows.c2[t]=c2; rows.st[t]=st; rows.r[t]=r
            end
            append!(out,rows)
        end
    end
    out
end

function checked_opt(f,start; maxiter=1000)
    res=Optim.optimize(f,start,Optim.LBFGS(),Optim.Options(iterations=maxiter,show_trace=false); autodiff=AutoForwardDiff())
    Optim.converged(res) || error("subject optimizer failed: $(Optim.summary(res)); min=$(Optim.minimum(res))")
    isfinite(Optim.minimum(res)) || error("non-finite optimized objective")
    Optim.minimizer(res), Optim.minimum(res), Optim.iterations(res)
end

function gauss_prior(x,mu,invS,ldS,data,lik)
    diff=x-mu; dot(diff,invS,diff)/2 + ldS/2 + length(x)*log(2pi)/2 + lik(x,data)
end

function estep_subject!(spec,data,subjects,i,mu,invS,ldS,x,h,l,optim_iters,optimizer_maxiter)
    sid=subjects[i]; d=data[data.sub .== sid,:]
    f=z->gauss_prior(z,vec(mu[i,:]),invS,ldS,d,spec.likelihood)
    xi,li,oi=checked_opt(f,vec(x[i,:]);maxiter=optimizer_maxiter)
    H=ForwardDiff.hessian(f,xi); isposdef(Symmetric(H)) || error("$(spec.name): non-positive subject Hessian for $sid")
    l[i]=li; optim_iters[i]=oi; h[:,:,i]=inv(H); x[i,:]=xi
    nothing
end

function fit_hier(spec,data,subjects; startbetas=spec.starts, startsigma=ones(length(spec.params)), startx=nothing, emtol=1e-3,maxiter=1000, optimizer_maxiter=1000, threaded=true)
    p=length(spec.params); X=ones(length(subjects),1); betas=reshape(copy(startbetas),1,p); sigma=Diagonal(copy(startsigma)); x=startx===nothing ? repeat(betas,length(subjects),1) : copy(startx)
    h=zeros(p,p,length(subjects)); l=zeros(length(subjects)); oldpack=[vec(betas');diag(sigma)]; converged=false; it=0; lastdelta=Inf; optim_iters=zeros(Int,length(subjects))
    for iter in 1:maxiter
        it=iter; mu=X*betas; invS=inv(sigma); ldS=logdet(sigma)
        if threaded
            Threads.@threads for i in eachindex(subjects)
                estep_subject!(spec,data,subjects,i,mu,invS,ldS,x,h,l,optim_iters,optimizer_maxiter)
            end
        else
            for i in eachindex(subjects)
                estep_subject!(spec,data,subjects,i,mu,invS,ldS,x,h,l,optim_iters,optimizer_maxiter)
            end
        end
        betas=reshape(vec(mean(x,dims=1)),1,p); centered=x .- betas
        nsigma=Diagonal(vec(mean(centered.^2,dims=1)) .+ [mean(h[j,j,:]) for j in 1:p])
        all(diag(nsigma).>0) || error("$(spec.name): non-positive group variance")
        sigma=nsigma; newpack=[vec(betas');diag(sigma)]
        all(isfinite,newpack) || error("$(spec.name): non-finite EM parameter")
        lastdelta=maximum(abs.(newpack.-oldpack)./abs.(oldpack))
        if lastdelta<emtol; converged=true; break; end
        oldpack=newpack
    end
    converged || error("$(spec.name): EM did not converge in $maxiter iterations (last relative change=$lastdelta)")
    (betas=betas,sigma=sigma,x=x,h=h,l=l,iterations=it,relative_change=lastdelta,optimizer_iterations=optim_iters)
end

function iaic(fit,p,nsub)
    lml=-p/2*log(2pi)*nsub+sum(fit.l)-sum(logdet(fit.h[:,:,i]) for i in 1:nsub)/2
    lml+2p
end

function fit_full_best(spec,data,subjects;threaded=true)
    best=nothing; bestscore=Inf; start_scores=Float64[]; start_iterations=Int[]
    for st in spec.startbank
        cand=fit_hier(spec,data,subjects;startbetas=st,maxiter=1000,threaded=threaded)
        score=iaic(cand,length(spec.params),length(subjects))
        push!(start_scores,score); push!(start_iterations,cand.iterations)
        if score<bestscore; best=cand; bestscore=score; end
    end
    best===nothing && error("$(spec.name): no fitting start succeeded")
    (fit=best,score=bestscore,start_scores=start_scores,start_iterations=start_iterations)
end

function loso(spec,data,subjects; maxiter=1000,optimizer_maxiter=1000,return_diagnostics=false,threaded=true)
    full=fit_full_best(spec,data,subjects;threaded=threaded); fullfit=full.fit
    scores=zeros(length(subjects))
    diagnostics=NamedTuple[]
    for i in eachindex(subjects)
        train=[subjects[1:i-1];subjects[i+1:end]]; train_idx=[1:i-1;i+1:length(subjects)]; startx=fullfit.x[train_idx,:]
        loo=fit_hier(spec,data,train;startbetas=vec(fullfit.betas),startsigma=diag(fullfit.sigma),startx=startx,maxiter=maxiter,optimizer_maxiter=optimizer_maxiter,threaded=threaded)
        sid=subjects[i]; held=data[data.sub .== sid,:]; mu=vec(loo.betas); invS=inv(loo.sigma); ldS=logdet(loo.sigma)
        f=z->gauss_prior(z,mu,invS,ldS,held,spec.likelihood); x,_,heldout_optimizer_iterations=checked_opt(f,vec(fullfit.x[i,:]);maxiter=optimizer_maxiter)
        H=ForwardDiff.hessian(f,x); isposdef(Symmetric(H)) || error("$(spec.name): invalid heldout Hessian for $sid")
        scores[i]=-length(mu)/2*log(2pi)+f(x)+logdet(H)/2
        push!(diagnostics,(subject=Int(sid),full_em_iterations=fullfit.iterations,full_em_relative_change=fullfit.relative_change,
            full_start_scores=join(full.start_scores,";"),full_start_iterations=join(full.start_iterations,";"),
            loo_em_iterations=loo.iterations,loo_em_relative_change=loo.relative_change,
            loo_optimizer_iterations_mean=mean(loo.optimizer_iterations),loo_optimizer_iterations_max=maximum(loo.optimizer_iterations),
            heldout_optimizer_iterations=heldout_optimizer_iterations))
    end
    all(isfinite,scores) || error("$(spec.name): non-finite LOSO score")
    return_diagnostics ? (scores=scores,diagnostics=diagnostics) : scores
end

function load_fits(spec)
    isfile(spec.fit_path) || error("missing participant fit table: $(spec.fit_path)")
    CSV.read(spec.fit_path,DataFrame)
end

function validate_inventory()
    ss=specs(); length(ss)==18 || error("expected 18 candidates")
    for task in unique(s.task for s in ss)
        d=load_task(task); ids=sort(unique(d.sub)); n=length(ids)
        task_specs=filter(s->s.task==task,ss)
        for s in task_specs
            f=load_fits(s); length(unique(f.subject))==n || error("$(s.name): fit subject count does not match $task")
            Set(f.subject)==Set(ids) || error("$(s.name): fit subject IDs differ from $task data")
            all(p->Symbol(p*"_mean") in propertynames(f),s.params) || error("$(s.name): fit table missing parameter columns")
        end
    end
    ss
end

function winner_label(totals::AbstractDict{<:AbstractString,<:Real})
    isempty(totals) && error("no candidate scores")
    vals=collect(values(totals)); all(isfinite,vals) || error("non-finite candidate total")
    best=minimum(vals); winners=sort([String(k) for (k,v) in totals if v==best])
    length(winners)==1 ? only(winners) : "ambiguous_tie"
end

function binomial_interval(k::Integer,n::Integer; level=0.95)
    0<=k<=n && n>0 || error("invalid binomial counts $k/$n")
    alpha=1-level
    lo=k==0 ? 0. : quantile(Beta(k,n-k+1),alpha/2)
    hi=k==n ? 1. : quantile(Beta(k+1,n-k),1-alpha/2)
    (lo,hi)
end

end # module
