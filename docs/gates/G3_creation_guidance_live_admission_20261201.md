# G3 — Approved 36-slot creation-guidance collection adapter (2026-12-01 KST)

Issue #247 / Draft PR #250. Follow-up to 0bb0f26eba16bd1301a05fad6e4567849be0f6e9. No frozen task, prompt, compiler, grader or historical experiment changes.

## Scope and admission

The new `tools/creation_guidance_ablation_live.py` reuses the existing 36-slot offline input/ledger and approved SDK transport. Default invocation is local preflight only. Collection requires the exact external approval file hash, fresh scope OWN_GUIDANCE_ABLATION_36_SLOT_COLLECTION_ONLY, explicit OWN source transfer and collection consent, $0.30 token estimate cap, count/non-token cost review, named operator, maximum 24h validity and matching configured organization/project. Candidate execution is not authorized. The prior nine-slot approval is not reusable. No approval is supplied or generated.

The fixed private LOCALAPPDATA directory is separate from the checkout and prior cohorts. A durable exclusive run marker binds approval and manifest before DB creation. Missing or empty/replaced DB with missing policy or roster fails closed; SQLite mode=rw avoids implicit creation on reopen. This is not a host-wide tamper-proof ledger or provider billing cap. No recovery from uncertain dispatch or approval expiry is supplied; manual reconciliation would require a separate reviewed change. Every dispatch retains the existing one-use claim, exact wire-body validation, endpoint/routing restriction, no redirects/retries, bounded receipt and full reserve on unknown usage.

## Reproduction and evidence

    .\.venv\Scripts\python.exe -u -m unittest -v tests.test_creation_guidance_ablation_live tests.test_creation_guidance_ablation_collection
    .\.venv\Scripts\python.exe -u -m tools.creation_guidance_ablation_live

Final observed 13/13 PASS (33.807 s unittest; 42.741 s remote wall, exit 0). Six new adapter tests and seven prior offline tests. All approved-path HTTP requests intercepted by MockTransport; no real network requests. The new full-roster test asserts 72 requests in frozen order (36 count + 36 generation), 36 rejected synthetic responses accounted, 62100 micro-USD simulated settled, zero remaining reservation, no replay on reopen, no execution. Negative tests: absent/wrong/expired approval, prior scope, wrong routing, candidate execution consent, revoked approval at SDK hook and consumed wire claim, changed request, timeout, wrong ledger, missing/empty DB and replacement approval. Existing offline regressions pass including receipt tampering and unpriced cache. Initial rerun had one test error because OpenAI SDK wrapped the hook's TextSubmissionBlocked in APIConnectionError; test now asserts exact cause and zero mock wire calls. No admission relaxation. Earlier process session outputs were unavailable and were not counted as passes.

Actual local preflight exit 0: configured_credentials_present=true, model=gpt-6-luna, sdk_verified=true, slots=36, manifest_sha256=a5c5cffc2bd4f60b47bff781f6ead373454fe84276e9a35687afa3a6db2f061e, reserve_micro=270000, cap_micro=300000, approval_file_present=false, db_present=false, run_claim_present=false, candidate_execution_authorized=false, provider_calls=0. This checks local credential configuration only, not server authentication. Zero actual model calls, cost, official scores or candidate execution.

## Next gate

Separate six-source trusted Python worker admission and independent native grading, using the existing pinned local Docker isolation architecture. Review source/candidate hashes and execute only exact admitted developer controls. Actual model-generated Python needs separate reviewed admission. No live 36-slot collection before explicit new owner budget/source-transfer approval and remaining evaluation readiness. The proposed $0.30 estimate is not an invoice guarantee; existing frozen 36-slot experiment remains unchanged.
