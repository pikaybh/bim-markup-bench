# G3 — Operator-gated OWN live collection candidate (2026-11-30)

Issue #247 / Draft PR #250. Follow-up to 62a78bc. The live collection code is implemented; actual provider access is NOT verified. No actual paid calls, source transfer, approval or generated candidate execution in this change. The original frozen 36-task/108-slot plan and proposed OWN manifest remain byte-identical.

## Admission and exact wire contract

src/runner/own_pilot_live_collection.py provides a default zero-network local preflight and explicit --collect --approval-sha256 mode. Separate LIVE_MODE policy and fixed single proposal database in the current Windows user's LOCALAPPDATA/bim-markup-bench-own-pilot-v1, outside checkout. The operator must supply approval.json and its exact hash, and a dedicated OWN_PILOT_OPENAI_API_KEY environment variable; neither is created by this implementation. Approval is valid for <=24 hours, binds the exact frozen manifest/source SHA, dated model, standard prices and $0.15 proposed model-token cap, named operator, explicit organization/project, OWN-only transfer/collection consent and review of count endpoint and non-token costs. Candidate execution authorization must be false. Example config contains false/empty values and cannot authorize a run. Approval is a trusted operator attestation, not a cryptographic identity signature.

The fixed proposal ledger reuses durable reservation/receipt transitions but uses a distinct approval-bound policy. Mock and live collection ledgers are mutually rejected by the other entrypoint. The CLI makes at most one arm's count + generation request per explicit invocation, ordered D_MANAGED / I_NATIVE / D_FULL, no retry. Explicit OpenAI SDK 2.48.0, HTTPX 0.28.1, TLS verification default, exact HTTPS api.openai.com/v1, organization/project headers, redirects/proxy environment disabled, zero SDK retries. A one-use wire guard checks exact frozen serialized request body and durable process claim, approved scope still valid and original source hash unchanged, before the transport sends. Count body and count settlement are atomic, generation raw body and receipt settlement are atomic; both bounded to 1 MiB after receipt. Unknown count/usage, timeout, malformed or over-cap response or unpriced positive cache-write count blocks later dispatch and retains reserve. In-flight claim persists across restart; a settled COUNT_READY may resume generation only. No live response automatically executed, no evaluation artifact published.

Local run guard is not a server-side spending limit or protection against a privileged operator deleting/replacing the DB, changing LOCALAPPDATA or Python code. Operator must keep one durable run directory, inherited Windows ACL restricted to trusted user and backups/retention appropriate to raw model responses. Do not copy raw response bodies into Git. 90s SDK timeout is not a guaranteed total wall-clock bound. Response size is checked after SDK receive, not a streaming HTTP memory bound. Model-token cost estimates use standard uncached rates, no cached discount; provider invoice reconciliation remains manual. Count endpoint pricing, regional/other charges and applicable account-specific costs require operator review before collection; the $0.15 cap is not a guarantee of final bill. Model access and actual receipt semantics are unverified. store=false is not a zero-retention guarantee.

Official docs reviewed 2026-11-30:
- https://developers.openai.com/api/docs/models/gpt-5.4-mini (dated snapshot, $0.75 input / $4.50 output per million, regional uplift)
- https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count
- https://developers.openai.com/cookbook/articles/per_run_spending_controller_responses_api

## Operator steps (not performed)

1. Explicitly approve the fixed model, three OWN-only generation requests, source transfer (including count requests), storage and proposed $0.15 standard token budget. Confirm count/other applicable costs and model entitlement in the actual API project. Do not approve external corpus.
2. In the Windows user shell, create the fixed private run folder, copy configs/own_g3_pilot_collection_approval.example.json as approval.json, review/fill actual organization/project, operator and UTC validity window, and explicitly set consent/review flags only after review. Do not set candidate execution true. Do not commit the filled file. Keep the same approval hash for the run; expiration/change blocks further calls rather than renew/retry.
3. Securely set OWN_PILOT_OPENAI_API_KEY in the same operator process environment (not in source, logs, chat or command history). Preflight:
       .\.venv\Scripts\python.exe -m src.runner.own_pilot_live_collection
4. Only when authorized, compute SHA of the actual approval file and invoke one arm:
       $root=Join-Path $env:LOCALAPPDATA 'bim-markup-bench-own-pilot-v1'
       $sha=(Get-FileHash (Join-Path $root 'approval.json') -Algorithm SHA256).Hash.ToLower()
       .\.venv\Scripts\python.exe -m src.runner.own_pilot_live_collection --collect --approval-sha256 $sha
   Inspect the receipt/estimate/blocked status before each remaining explicit invocation. Do not retry unknown states, reset the DB, or bypass expired approval. Verify actual billing independently.
5. Candidate evaluation of real responses is a separate reviewed gate; do not use the mock-only evaluator with this ledger. Python remains restricted to trusted developer controls in the prior evaluator.

## Evidence

Actual Windows preflight: proposal hash verified, SDK verified, approval absent, dedicated key absent, private live run DB absent, provider_calls=0, model_launch_allowed=false. No credential values inspected. All live transport tests explicitly replace HTTP client with HTTPX MockTransport; six wire requests in the positive test are intercepted, not actual provider calls. Eight new tests cover missing/changed consent, wrong scope/hash/expiry, missing credentials, exact SDK body and project headers, persisted count/generation receipts, duplicate stage attempt even through a new client, interrupted claim, unpriced cache write and unknown failures, mock/live DB and execution separation. Final 59/59 targeted tests PASS (30.239s), including real Docker alternate developer control and 138-record parity from prior work. No live approval, real model access, billing receipts, or provider execution evidence.

Reproduce offline:
    .\.venv\Scripts\python.exe -m src.runner.own_pilot_live_collection
    $env:OWN_ACTUAL_DOCKER_CONTROL='1'
    .\.venv\Scripts\python.exe -u -m unittest -q tests.test_own_pilot_live_collection tests.test_own_pilot_artifact_evaluation tests.test_own_pilot_durable_transport tests.test_own_pilot_protocol_candidate tests.test_own_common_runner tests.test_three_arm_candidate_contract tests.test_durable_budget_dryrun

Next: obtain explicit owner approval and securely configure the API project credential, collect actual model responses within this fixed small OWN protocol, then independently review/authorize real-response evaluation. No external source or official score; no more developer-control runs are needed solely to prove the already-tested wire contract.
