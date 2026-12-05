# Claim audit and independent-source follow-up design — v0.1

2026-12-05; issue #255. Descriptive analysis only. No score or experiment
protocol changed. Follow-up is a proposed design, not a registered study
or authorization to acquire data or call a model.

## Claim audit

| Claim | Disposition | Evidence / restriction |
|---|---|---|
| The model directly edits XML final state | Supported for implemented direct arms | Generic literal text transport; stable-state diff and native graph reconstruction outside model loop; managed representation is partial. |
| Compact managed state is output-token efficient | Supported for three named cohorts | All-attempt reductions relative to Python 59.20%, 39.37%, 31.04%; includes failures and reasoning tokens. |
| The same reduction applies to total token usage or cost | Reject | Total reductions 7.245%, 0.225%, 0.182%; usage-based accounting is not invoice or measured equal-latency cost. |
| Managed XML is more accurate on general BIM tasks | Reject | Internal 46/48 vs Python 38/48 plus 3 unknown; repeated narrow wall tasks. V2 strict 2/11 each, mean composite 0.182 vs 0.565. V1 lower bound for Python mean exceeds managed mean. |
| Equal external strict rates establish noninferiority | Reject | Paired outcomes differ and sample is small; no preregistered margin or inference. |
| V2 demonstrates a causal improvement | Reject | Same development tasks and joint post-hoc changes; V1 unknowns remain unknown. |
| Official BIM-Edit performance or certified independent external sources | Reject | Independent scorer, capacity-selected 11 tasks, nine byte hashes not independent projects; prospective gate failed. |
| The experiment proves lower reasoning effort | Reject | Output tokens include reasoning and serialization; fewer generated tokens do not establish easier internal reasoning. |
| Valid source format implies semantic or physical correctness | Reject | Admission, native realization, score and strict preservation are separate stages. |

## Result interpretation to integrate into Discussion

The principal trade-off is not a monotonic XML-versus-code effect.
Compact state can encode intended properties without requiring the model
to synthesize every native operation, but the compiler must resolve
the full dependency graph. External V2: managed XML 3/11 admission
rejects, 5/11 compiler rejects, 3/11 scored native results (2 strict
passes); full XML 7/11 admission rejects, 3/11 compiler rejects,
1/11 scored result (0 strict passes); Python 2/11 candidate exceptions,
1/11 time-limit failure, 8/11 scored results (2 strict passes).
These terminal stages are descriptive and do not uniquely identify root
cause. The eight managed pipeline rejects must not be labeled model
reasoning failures or omitted to present an inflated success rate.

The stricter detailed graph increases generated output relative to
managed state in these cohorts, but the observations also differ in
editable base and syntax/validation policy. Do not attribute the gap
solely to granularity. The V2 partial-score advantage of Python persists
despite equal strict counts. Across three delete, four create and four
update tasks the subgroup estimates are unstable; no operation-level
inference is justified. The figures in figures/ visualize the frozen
results without pooling unlike metric families or treating unknown
outcomes as known. See methods_reproducibility_supplement_v0_1.md.

## Prospective independent-source study (DRAFT, BLOCKED)

Objective: compare D_MANAGED with I_NATIVE on independently prepared
edits under a frozen, reproducible protocol. D_FULL may be a prespecified
secondary arm, not a post-hoc replacement. The primary effect would be
the paired strict success difference, with an all-selected-task ITT
estimand; separately report common-supported subset determined before
model outcomes. Secondary: native composite, failure stages, all-attempt
output/total tokens, actual cost and end-to-end time with clearly defined
measurement boundaries. No noninferiority claim unless margin and
justification are prospectively specified.

1. Separate source steward and task/reference steward from implementation
   developers. Freeze project lineage, byte hashes, IFC schema, license,
   derivative/release/provider-transfer rights, task strata and source
   selection before developer visibility. Check shared GUIDs and
   provenance for lineage, without claiming GUID overlap alone proves
   identical buildings. Neither the previous nine candidates nor current
   11-task cohort qualifies by default.
2. Use fixed source-family clusters, balanced create/update/delete and
   direct/spatial/topological strata where feasible. Preserve all selected
   tasks and capability failures. Choose actual number of independent
   clusters and trials from a prospective precision/power calculation
   using justified target effect and intra-cluster dependence, not from
   selected observed favorable task results. No actual roster, N or
   seed chosen yet.
3. Freeze task-neutral grammar/compiler and Python policy; verify both
   deterministic D0/I0 witnesses on disjoint engineering sources. Specify
   public intent, dependency, preservation and validity check families
   allowing lawful alternative native realizations; steward seals
   reference/target data and grades separately. Validate positive and
   negative controls, false-reject scenarios, and reviewer agreement
   before launch. No scorer repair after observing model outcomes.
4. Match model snapshot, decode/reasoning, source observations, retrieval
   availability, submission and feedback rounds, output/input caps,
   time/resource limits and runtime version where possible. Report
   remaining structural asymmetry; do not claim pure syntax isolation.
   Randomize/counterbalance arm order within source/task and record
   provider timestamps and model identity. Repeat stochastic samples
   under a fixed schedule; do not retry failed slots selectively.
5. Predefine immutable run ledger and terminal statuses, all-attempt
   denominators and unknown bounds. Cluster-aware paired analysis uses
   source family as resampling unit, with exact seeds, confidence
   procedure, multiplicity and sensitivity analysis frozen in advance.
   Report descriptive results separately from confirmatory inference.
6. Admission requires independent lineage and licensing certification,
   sealed references and reviewer, task-neutral capability checks,
   frozen statistical plan, provider identity/transfer/retention and
   explicit owner budget approval. Prospective candidates must not be
   opened or scored by the development agent before that boundary.

Launch status: BLOCKED. Provider/model snapshot, sampling seed, sample
size, roster and paid budget are not yet authorized. No source acquisition,
model calls or evaluation in this change. The old nine-candidate gate
remains unchanged (27 planned slots, zero executed). This is a future
study, not evidence of completed confirmatory validation.
