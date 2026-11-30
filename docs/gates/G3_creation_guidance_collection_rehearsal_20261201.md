# G3 — Offline durable creation-guidance collection rehearsal (2026-12-01 KST)

Issue #247 / Draft PR #250. Additive follow-up to 7916a8643d7856ea05b3a5fcd0bdce15ebebdf4f. Same research branch and single worktree. No change to the frozen design, old responses, scorer, compiler, official benchmark or main.

## Scope

`tools/creation_guidance_ablation_collection.py` reconstructs six OWN sources and all 36 generation/count request identities from the existing pinned manifest (SHA256 a5c5cffc2bd4f60b47bff781f6ead373454fe84276e9a35687afa3a6db2f061e). It checks the immutable source, arm base, task order, guidance/oracle hashes and request hashes before durable claims. The existing SQLite claim/artifact machinery, cache-aware receipt pricing and count/generation settlement are reused; no approved live transport or credential loader is invoked by this rehearsal.

The mock-only SDK transport has no provider dispatch path in this module. No candidate Python execution, actual model response or native evaluation is admitted. The 300000 micro-USD cap and 270000 micro-USD initial reserve are simulated limits, not approval or incurred cost. A completed malformed response remains a counted, rejected attempt; uncertain dispatch retains the reserve and stops later slots. Reopened ledgers replay the cached receipts, reject tampering and never replay completed or in-flight requests.

## Reproduction

    .\.venv\Scripts\python.exe -m unittest -v tests.test_creation_guidance_ablation tests.test_creation_guidance_candidate tests.test_own_crud_live_collection
    .\.venv\Scripts\python.exe -m unittest -v tests.test_creation_guidance_ablation_collection

Observed on Windows local venv: existing 12/12 PASS (29.541 s); final new 7/7 PASS (68.137 s unittest, 138.586 s remote wall). The earlier 5-test implementation passed in 24.151 s; superseded by the final 7-test run. A transient test-file newline syntax error was fixed before the final run. No package installation; pytest was unavailable, so repository-specified unittest was used.

New tests:
- 36/36 mock count and generation receipts in exact order (72 intercepted HTTP requests); reopen per slot, completion replay does not dispatch; 36 deliberately malformed submissions remain accounted, simulated settled cost 62100 micro-USD, no reserve remains.
- Six valid text-admission fixtures across the first source's six cells; 12 intercepted requests; no candidate execution or grade. The I_NATIVE fixture is a source copy and does not claim correct wall creation.
- Timeout, unknown cache TTL, duplicate response ID, in-flight reopen, altered receipt, wrong transport type and source/request drift halt or reject; no retries.
- All mock runs use temporary DB/source paths. Zero real provider calls, zero new actual spend, zero official tasks scored.

## Limitations and next gate

Offline rehearsal only, not a live 36-slot collector or general execution admission. The DB policy is not a host-wide security boundary. Mock counts/usage are fixtures, not provider billing or model results. No independently blinded cohort or external-source rights established. Before new dispatch, implement a separate reviewed live approval/admission adapter bound to this frozen roster, private fixed run path, credential routing and explicit new owner approval; separately review six-source Python isolation/admission and native scoring. Preserve the existing 9-slot ITT result unchanged.
