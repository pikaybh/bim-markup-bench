# G3 — Prospective paired creation guidance ablation (2026-12-01 KST)

Issue #247 / Draft PR #250. Follow-up to eaa5b03. Frozen offline proposal; no model calls, no new approval, no collection database and no general Python execution admission. Prior one-case and nine-slot actual trials are unchanged.

## Design

Six distinct repository-authored synthetic source families (Gallery, Pavilion, Atrium, Archive, Concourse, Lounge), each with a new positive-X freestanding wall creation task. These are new developmental fixtures, not certified unseen or representative samples. Each task receives six conditions: D_FULL, D_MANAGED and I_NATIVE, crossed with baseline and clarified guidance. All six conditions share the same exact source, public task, authoring treatment within arm, model/settings, attempt and token limits, and independent native grading core. The only within-arm change is the shared note and associated catalog/precedence wording. No previous answer, reference IFC or evaluation feedback is included in the request.

The six sequences use a Williams balanced design. Each condition appears exactly once in each of the six within-task positions; each directed adjacent pair occurs exactly once across the six tasks. This balances within-task sequence position/first-order adjacency, not global provider drift or every possible higher-order carryover. The requests are stateless with no conversation history. No seed or deterministic sampling claim.

## Frozen request inventory and budget

configs/own_g3_creation_guidance_ablation_v1.json SHA256 a5c5cffc2bd4f60b47bff781f6ead373454fe84276e9a35687afa3a6db2f061e. Contains all six public tasks/source hashes, 36 exact generation and count request hashes, source target hashes, case specification hashes, order and local reference-token counts. Generated and reproduced byte-identically in independent Python processes. Clarification SHA256 897651b58bc968b6be3e752d9e6a2e6a0235b2a6dfc984dd8726087e6b8efc9d; unchanged grading core SHA256 a33c95eae894e4e8af17569fd053a7deaf8cb614c59c38bd5e9135d17e68d5a9.

All 36 full instructions+input local counts fit existing 20k limit: cl100k 6598–7330, o200k 6536–7266. Actual provider input counts remain unknown. Existing Luna model, low reasoning, output cap 6k, one attempt per slot, no feedback or retry. Under existing cache-aware accounting and count contingency, 7500 micro-USD reserve per slot, 270000 micro-USD total ($0.27); proposed token budget $0.30, not approved. This is a conservative local reservation, not a guarantee of actual provider billing. No additional paid scope granted under prior consumed approvals.

## Prospective analysis rules

Primary outcome: strict independent native grade PASS per scheduled slot, with denominator six per condition. Retain invalid submissions, compiler rejections and incorrect native results as failures; report infrastructure/admission/unknown-dispatch blocks separately and do not mislabel them as demonstrated model errors. Do not claim a complete paired experiment if slots remain unresolved. No repair or re-prompt.

Within each representation, pair the baseline and clarified outcomes for the same task. Report both-pass, baseline-only, clarified-only and neither-pass counts plus unresolved pairs. Report the net difference in successes over six tasks and per-task all-attempt input/output/total token differences; do not condition the primary comparison on success. Report paired-success token comparison only as secondary and disclose exclusions. Compare the three representations within the same guidance condition. Costs include cached-write/read categories and a separately labeled count contingency; invoice remains unverified until reconciled. Distinguish submission admission, compile failure, native grade, and environment failure. Do not treat 36 slots as 36 independent task samples; six paired tasks per arm, exploratory, no confirmatory statistical superiority claim. The note is a combined documentation-and-length intervention, not a token-length-matched placebo; observed differences cannot isolate wording from added context length. No generalization beyond the simple wall creation family.

## Offline verification and next gates

Reproduction:
    $tp=(python -c 'import sys; print(sys.executable)')
    .\.venv\Scripts\python.exe -m tools.creation_guidance_ablation --tokenizer-python $tp
    .\.venv\Scripts\python.exe -m unittest -v tests.test_creation_guidance_ablation tests.test_creation_guidance_candidate tests.test_own_crud_live_collection

The tests reconstruct all 36 request identities, verify the guidance-only within-arm contrast and exercise 18 developer controls (one per representation per source, shared compiler across guidance variants). Native controls are trusted host references only, not model-generated code or matched execution runtimes. No model score generated. Next implement a separate durable 36-slot collector with prospectively bound source/request hashes and cache-aware accounting, then obtain explicit new budget authorization. Actual Python execution requires separate reviewed script/source admission; existing three-source worker does not authorize these six sources. No official benchmark rights/scorer changes.
