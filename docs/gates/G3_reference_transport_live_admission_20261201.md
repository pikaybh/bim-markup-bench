# G3 — Approval-gated factorial collection adapter (2026-12-01 KST)

Issue #247 / Draft PR #250. Follow-up to 02c63d6. Separate live adapter for the frozen 144-slot reference/transport factorial; no actual API request or candidate execution in this checkpoint.

## Admission and cost control

tools/reference_transport_live.py binds the exact manifest ad484d3b872fe3a1ff77696fb9356a1f1b5caffac357ca805c9433d8daad368f, isolated controls 3fe6e593ee9ceb078b748c056a1eab646615c9e36abf50eb49fc1b83fb746309 and mock evidence d55a852b1f39e3723c16aed9bbf26c06a5bbd03d1a6c91ddf6b0f60e4d1d6c29. Separate fixed private run directory; explicit owner approval SHA, collection-only scope OWN_REF_TRANSPORT_144_SLOT_COLLECTION_ONLY, OWN synthetic data transfer, route, price policy, count/non-token cost review, named operator and validity <=24 h. Previous approval cannot be reused. Candidate execution authorization false. No approval file created by the adapter.

Official model pricing checked 2026-12-01: https://developers.openai.com/api/docs/models/gpt-6-luna . Standard input $0.10, output $0.50, cached input $0.01, 30-minute cache write $0.125 per million tokens. Count contingency $0.10/million is an engineering reserve, not a verified separate charge. 144 x $0.0075 = $1.08 reserved, proposed $1.20 token-estimate cap; no provider billing guarantee. Unknown/unpriced cache usage stops dispatch. Actual invoice reconciliation and model entitlement not verified by this checkpoint.

Exclusive run marker binds approval and manifest before DB initialization. Reopen uses SQLite mode=rw and checks tables/policy/144-slot roster; missing or empty DB fails closed. One-use stage claim, exact wire request, endpoint, route and approval checks before sending, no automatic retries. No recovery from uncertain dispatch or expired approval provided; not protection against complete malicious rollback of all local artifacts. The new class reuses the frozen offline validator and existing SDK transport without altering previous experiments.

## Evidence

    .\.venv\Scripts\python.exe -u -m tools.reference_transport_live
    .\.venv\Scripts\python.exe -u -m unittest -v tests.test_reference_transport_live

Actual preflight: configured credentials present, SDK verified, model gpt-6-luna, 144 slots, no approval/claim/DB, provider calls 0, actual model access not verified. All six adapter tests passed (165.201 s unittest, 172.579 s combined remote wall, exit 0). Full approved-path test uses fake credentials/approval in temporary directory and intercepted HTTP only: 288 mock requests in exact order, reopened after 48/96 slots, 72 accepted text fixtures, 60 rejected, 12 incomplete, $0.248400 simulated accounted, zero reserve, no duplicate dispatch after completion. Tests also cover absent/incorrect/expired scope, route and price/evidence mismatch, revoked approval at wire guard, one-use claim, wrong ledger, changed body, timeout/reopen, missing/empty DB and replacement approval. Dependency datetime.utcnow deprecation warning only. No model-performance inference, actual requests, official benchmark scores or generated candidate execution.

## Next gate

Explicit new owner approval for the 144-slot OWN synthetic data transfer and $1.20 estimated token budget including count/non-token uncertainty; then actual collection only. Later actual evaluation requires separate exact reviewed candidate admission. External benchmark data rights and scorer provenance remain unresolved.
