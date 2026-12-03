# Independent full-data ML. Model equations and transforms have one authority.
const RETAINED = normpath(joinpath(@__DIR__, "../full_data_recovery_20261122/execution"))
const SOURCE_ROOT = joinpath(RETAINED, "retained_full_data_source_v2")
const MODEL_DIR = joinpath(SOURCE_ROOT, "figureS7/model_identifiability")
include(joinpath(MODEL_DIR, "analysis.jl"))
const M = ModelIdentifiability
using CSV, DataFrames, Optim, SHA, TOML, LinearAlgebra

const OFFSETS = (0., -1., 1.)
const MAXITER = 5000
const FTOL = 1e-8
const DESCENT_TOL = 1e-7
const RADII = (1e-3, 1e-2)
digest(path) = bytes2hex(open(sha256, path))
natural(spec, x) = [M.transformed(v, t) for (v,t) in zip(x, spec.transforms)]

function point_objective(spec, data, x)
    length(x) == length(spec.params) || error("parameter dimension differs")
    all(isfinite, x) && all(isfinite, natural(spec, x)) || return Inf
    value = spec.likelihood(x, data)
    isfinite(value) || error("nonfinite likelihood at finite representable parameters")
    Float64(value)
end

function directions(p)
    axes = [Float64[i == j for i in 1:p] for j in 1:p]
    signs = [Float64[iszero(mask & (1 << (j-1))) ? -1 : 1 for j in 1:p] / sqrt(p)
             for mask in 0:((1 << p)-1)]
    vcat(axes, [-v for v in axes], signs)
end

function scan_directions(objective, x)
    minimum(objective(x .+ radius .* direction) for radius in RADII for direction in directions(length(x)))
end

function require_estimate(spec, data, x, nll, converged, best)
    converged || error("final ML polish did not converge")
    isfinite(nll) && all(isfinite, x) && all(isfinite, natural(spec,x)) || error("nonfinite ML estimate")
    abs(point_objective(spec,data,x)-nll) <= 1e-10 || error("plain likelihood recomputation differs")
    nll <= best + DESCENT_TOL || error("final point discards a lower recorded/checked incumbent")
end

function fit_subject(spec, data; maxiter=MAXITER, diagnostics=NamedTuple[])
    best = Ref(Inf); incumbent = Ref(copy(spec.starts)); rejected = Ref(0)
    function objective(x)
        value = point_objective(spec, data, x)
        if isfinite(value)
            if value < best[]; best[] = value; incumbent[] = copy(x); end
        else
            rejected[] += 1
        end
        value
    end
    function search(start, stage, index, offset; polish=false)
        method = polish ? Optim.NelderMead(initial_simplex=Optim.AffineSimplexer(a=.05,b=.05)) : Optim.NelderMead()
        res = Optim.optimize(objective, copy(start), method,
            Optim.Options(iterations=maxiter, g_abstol=FTOL, show_trace=false))
        push!(diagnostics, (; stage, attempt=index, offset, converged=Optim.converged(res),
            iterations=Optim.iterations(res), status=Optim.converged(res) ? "converged" : "not_converged",
            nll=Optim.minimum(res), latent=join(Optim.minimizer(res),';'),
            best_nll=best[], best_latent=join(incumbent[],';'), rejected_proposals=rejected[]))
        res
    end
    for (i,offset) in enumerate(OFFSETS)
        search(spec.starts .+ offset, "search", i, offset)
    end
    isfinite(best[]) || error("no finite ML incumbent")
    res = search(incumbent[], "polish", 1, 0.; polish=true)
    x = copy(Optim.minimizer(res)); nll = point_objective(spec,data,x)
    scan_directions(objective,x)
    if best[] < nll - DESCENT_TOL
        res = search(incumbent[], "polish", 2, 0.; polish=true)
        x = copy(Optim.minimizer(res)); nll = point_objective(spec,data,x)
        scan_directions(objective,x)
    end
    require_estimate(spec,data,x,nll,Optim.converged(res),best[])
    (; x, nll, best_nll=best[], diagnostics, rejected_proposals=rejected[])
end

function fit_all_subjects(spec, data, subjects)
    sort(unique(Int.(data.sub))) == subjects && !isempty(subjects) || error("full subject membership differs")
    scores, diagnostics = NamedTuple[], NamedTuple[]
    for subject in subjects
        rows = data[data.sub .== subject,:] # Preserves original within-subject trial order.
        fit = fit_subject(spec, rows)
        # Re-evaluate the original plain NLL immediately before constructing a score.
        nll = point_objective(spec, rows, fit.x)
        require_estimate(spec,rows,fit.x,nll,true,fit.best_nll)
        p, trials = length(spec.params), nrow(rows)
        trials > 0 || error("empty participant")
        values = natural(spec,fit.x)
        saturated = count(i -> spec.transforms[i] == :phi && values[i] in (0.,1.), eachindex(values))
        push!(scores, (; subject, model=spec.name, trials, choice_terms=trials*(spec.task=="twostep" ? 2 : 1),
            k=p, nll, penalty=p*log(trials), bic=2nll+p*log(trials), latent=join(fit.x,';'),
            natural=join(values,';'), saturated_probability_parameters=saturated,
            max_abs_latent=maximum(abs,fit.x), best_checked_nll=fit.best_nll, converged=true))
        append!(diagnostics, [(; subject, row...) for row in fit.diagnostics])
        println("ML $(spec.task)/$(spec.name) subject=$subject nll=$nll"); flush(stdout)
    end
    DataFrame(scores), DataFrame(diagnostics)
end

function main_ml(args; specs=M.specs())
    request, output = args
    source = TOML.parsefile(request); identity = source["identity"]
    for (path, expected) in source["source_hashes"]
        digest(joinpath(SOURCE_ROOT,path)) == expected || error("frozen source checksum differs: $path")
    end
    digest(@__FILE__) == identity["caller_sha256"] || error("ML caller checksum differs")
    digest(joinpath(@__DIR__,"run_unit.py")) == identity["runner_sha256"] || error("ML runner checksum differs")
    digest(source["cohort_path"]) == identity["cohort_sha256"] || error("cohort checksum differs")
    spec = only(s for s in specs if s.task == identity["task"] && s.name == identity["candidate"])
    scores, diagnostics = fit_all_subjects(spec,CSV.read(source["cohort_path"],DataFrame),source["subjects"])
    mkpath(output)
    CSV.write(joinpath(output,"subject_scores.csv"),scores)
    CSV.write(joinpath(output,"search_diagnostics.csv"),diagnostics)
    summary = merge(identity, Dict{String,Any}("status"=>"complete", "estimator"=>"independent participant maximum likelihood",
        "score_definition"=>"sum participant BIC: 2*NLL_i + k*log(T_i)",
        "subjects"=>source["subjects"], "n_subjects"=>nrow(scores), "parameter_names"=>spec.params,
        "parameter_transforms"=>string.(spec.transforms), "base_start"=>spec.starts,
        "n_latent_parameters"=>length(spec.params), "nll"=>sum(scores.nll), "penalty"=>sum(scores.penalty),
        "bic"=>sum(scores.bic), "trials"=>sum(scores.trials), "choice_terms"=>sum(scores.choice_terms),
        "trial_unit"=>"one row is one joint conditional trial", "optimizer"=>"Optim NelderMead",
        "maxiter"=>MAXITER, "g_abstol"=>FTOL, "start_offsets"=>collect(OFFSETS),
        "polish_simplex_a"=>.05, "polish_simplex_b"=>.05, "max_polishes"=>2,
        "descent_radii"=>collect(RADII), "descent_tolerance"=>DESCENT_TOL,
        "descent_directions"=>"both coordinate signs and all normalized sign vectors",
        "source_hashes"=>source["source_hashes"], "cohort_path"=>abspath(source["cohort_path"]), "julia_version"=>string(VERSION),
        "optim_version"=>string(pkgversion(Optim)), "dataframes_version"=>string(pkgversion(DataFrames)),
        "csv_version"=>string(pkgversion(CSV)), "limitations"=>"Local optimization and boundary/nonregular BIC; not Bayesian evidence or structural identifiability"))
    open(joinpath(output,"ml_summary.toml"),"w") do io; TOML.print(io,summary); end
end

if abspath(PROGRAM_FILE) == @__FILE__
    main_ml(ARGS)
end
