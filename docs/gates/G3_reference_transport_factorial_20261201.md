# G3 — Prospective reference x literal transport factorial v1 (2026-12-01 KST)

Issue #247 / Draft PR #250. Follow-up to d6d5844. Offline candidate, not a live launch or an official benchmark result.

## Objective and controls

The historical 36-slot trial (20 PASS, 16 FAIL) and its failure audit remain unchanged. The observed ten line-position/boundary failures and two legacy Levels authoring failures motivate separate prospective interventions. These are not counterfactual successes.

Three representations (D_FULL, D_MANAGED, I_NATIVE) x two reference bundles (legacy/current) x two generic literal text transports (line/exact): 12 conditions. Twelve new deterministic synthetic wall-creation source families, each exposed to all 12 conditions, total 144 slots. Same task/source bytes, full IFC and both XML observations shared across arms. Same Luna model, low reasoning, input 20k/output 6k caps, one submission, no tool calls, repair, feedback or retries. Exact transport retains filename/base SHA binding, no implicit mutation or schema relaxation. Existing identity clarification is held constant in all conditions. No historical responses or reference IFC outputs in prompts.

Reference factor replaces language.md and python.md (and corresponding catalog metadata). Legacy retains the original toy Building grammar and Python reference text, including the known mismatch with ManagedState. Current references describe actual IfcGraph v3 and ManagedState grammar and the unchanged Python import policy. All arms see the same reference texts within each condition. The current reference is a wall-scope guide, not a new compiler capability. Documentation content, length and emphasis change jointly; this is not a pure wording effect. The common legacy source-access/read-search/line-edit appendices are removed in ALL conditions and replaced by a shared no-tool, one-shot contract plus the specific transport syntax. Thus legacy/line in this cohort is NOT an exact reproduction of historical Baseline or Clarified. Transport changes only the explicit line/exact contract within a reference condition; same source bytes, editable target, identity and model settings. Exact string replacement is literal, unique against the original base, nonoverlapping and fail-closed; no BIM commands.

Williams 12-cell balanced design: each condition appears once at each within-task position, each directed adjacency appears exactly once across the 12 tasks. This does not balance all global provider drift, and no seed or deterministic generation claim is made. Twelve paired tasks, not 144 independent observations. Newly authored developmental sources, not independently certified blind or representative.

## Frozen prospective inventory

- configs/own_g3_reference_transport_factorial_v1.json SHA256 ad484d3b872fe3a1ff77696fb9356a1f1b5caffac357ca805c9433d8daad368f
- spec/own_graph_authoring_reference_v2.md SHA256 dc1381e179d14734604b3e9b30ced98be91e09ee4d5c47fe99cc98c50e1e539c
- spec/own_python_authoring_reference_v2.md SHA256 3c6de73c6c2d2c2d2cebd244c282b606ccf33b397a522defe5c82acd481d968d
- Unchanged native evaluator core SHA256 a33c95eae894e4e8af17569fd053a7deaf8cb614c59c38bd5e9135d17e68d5a9.

Manifest pins 12 source hashes, case specs, all 144 exact generation/count request hashes, target base hashes, reference hashes, order and measured reference BPE counts. cl100k 5948–7011; o200k 5918–6951. These are local reference counts, not provider counts. 144 x 7500 micro-USD provisional reserve = $1.08; proposed token-estimate cap $1.20, approved $0. No real API calls, no approval or real execution authorized. Price/route/count and other cost assumptions must be rechecked before any live request. External benchmarks remain out of scope.

## Prospective analysis

Primary: strict independent source-relative native grade per scheduled slot; keep malformed submissions, incorrect compilation/results as failures. Report execution/admission/infra unknowns separately; do not silently drop rows or mislabel infrastructure blocks. No repaired score. Denominator 12 per condition. Compare current vs legacy at fixed representation and transport, exact vs line at fixed representation and references, and representations at fixed reference and transport. Report both-pass, left-only, right-only, neither and unresolved task pairs, net success differences, and all-attempt paired input/output/total token differences. Analyze interaction as within-task difference of differences for each representation, with uncertainty and exclusions disclosed. Success-only token comparisons secondary. Exploratory descriptive analysis; small single-operation synthetic family cannot establish general superiority or noninferiority. Shared native grade is a surrogate, not official scorer. Keep host XML vs isolated Python execution-runtime difference explicit.

## Verification and remaining gates

    $tp=(python -c 'import sys; print(sys.executable)')
    .\.venv\Scripts\python.exe -u -m tools.reference_transport_factorial --tokenizer-python $tp
    .\.venv\Scripts\python.exe -u -m unittest -v tests.test_reference_transport_factorial tests.test_exact_text_replacement_candidate tests.test_creation_guidance_actual_analysis

New tests verify exact 144 request identities; reference and transport factors differ only in declared fields; identical shared source observations across arms; catalog SHA matching; immutable old manifest/results; current ManagedState grammar and import policy positive/negative checks. Combined 17/17 PASS (2.181 s), including prior six-source developer control byte parity. A dependency deprecation warning did not affect tests. Initial manifest attempts failed closed because LF-only editable-text line counting was incorrectly used on immutable reference/source observations. Legacy reference text is read with universal newlines like the previous harness, while original STEP bytes (including CRLF) remain unchanged and counted with the existing source observation routine. No manifest was written until successful. No changes to old artifacts or parser.

Remaining before launch: 12-source native developer controls for all arms with pinned isolated worker, verify exact transport integration into one-shot validation and shared native grading, implement separate durable collector/receipt replay and dry run with new roster and price cap, verify approved model/route/count cost assumptions, obtain explicit owner approval of new 144-slot scope and budget. No automatic reuse of prior 36-slot approval. No score claimed and no live adapter currently exists for this factorial. Existing official external data rights and scorer provenance remain separate gates.
