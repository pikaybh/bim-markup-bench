# G3 — Proposed OWN-only live pilot protocol (2026-11-30)

Issue #247 / Draft PR #250. Prospective smoke test proposal, not preregistration, live adapter, owner approval or model selection authority. Existing one-task developer control passed all three routes (ea4bbb6). Historical 36-task/108-slot candidate and all public data/scorer/rights boundaries unchanged.

## Candidate settings

Propose dated OpenAI snapshot gpt-5.4-mini-2026-03-17 (official model page checked 2026-11-30, https://developers.openai.com/api/docs/models/gpt-5.4-mini). Supports Responses API, low reasoning effort; standard input $0.75 and output $4.50 per million tokens. Model availability in this account and installed SDK compatibility NOT verified. Windows process OPENAI_MODEL unset, API key absent; no secret values read, no .env load, no API request. Explicit owner approval of exact model, OWN-only source transfer, and spend still required. Old P0 approval example is not this experiment's approval.

One OWN wall-height task, three independent generation requests in fixed prospective order D_MANAGED, I_NATIVE, D_FULL; same complete shared source/reference texts and instruction, treatment-specific target. No previous response/conversation, no tools, no retrieval, no retry, no evaluation feedback, concurrency 1. Reasoning low, plain text, truncation disabled, standard service tier, no streaming/background, store false. Output is exactly one raw literal JSON text-edit envelope. No repair, fences stripping or native BIM calls from XML arms. Same 20,000 input and 6,000 output (including reasoning) tokens and 32,768 UTF-8 envelope bytes per arm. Provider timeout proposal 90s; local evaluation admission 180s and native worker timeout 15s; not end-to-end matched runtime. One case cannot establish comparative accuracy or statistical significance.

## Proposed budget and actual input measurements

Standard uncached token-cost ceiling for three *in-cap* generations: 3 x (20000 x 0.75 + 6000 x 4.50)/1e6 = USD 0.126. Proposed total ceiling USD 0.15, owner-approved spend USD 0. Prices are standard token estimates, not a contractual billing cap; regional/tax/cache-write/additional fees, pricing changes and ambiguous provider usage must be independently checked before live. No discount assumed. A future durable controller must reserve prior to any dispatch and reconcile actual billed usage; stop on uncertainty, count mismatch or overrun. A cap cannot retroactively prevent a provider overrun.

Actual cached reference BPE measurement of the complete local instructions plus input text (not actual provider framing):

| Arm | cl100k | o200k |
|---|---:|---:|
| D_FULL | 11843 | 11740 |
| D_MANAGED | 11850 | 11746 |
| I_NATIVE | 11863 | 11759 |

All fit 20000 on both reference encodings. Provider input counts are null. Future exact count uses documented POST /v1/responses/input_tokens, https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count, with matching model/input/instructions/tool/truncation/reasoning/text settings. That endpoint is also external source transfer; no count request sent. Verify actual endpoint support and cost before calls. No hard claim that local BPE = provider count.

## Implementation and offline replay

src/runner/own_pilot_protocol_candidate.py builds request and count-request bodies, hashes canonical requests, and freezes proposed manifest configs/own_g3_pilot_proposed_v1.json, SHA256 5e892a3abd3161cbcd769db564324c86d8d073a16f94a21a3a621669b360fdd7. No actual provider client or dispatch entry point. ReceiptReplay is deliberately in-memory and accepts only synthetic replay; no billing authority or durable live ledger. One ordered dispatch per arm; no retry, duplicate response ID, concurrent dispatch, or further dispatch after uncertain usage. Usage must match snapshot, preflight count, bounds, and total; cached/reasoning tokens are separately tracked and reasoning already included in output. Missing usage, timeout, count mismatch, over-cap or wrong model retain full reserve (or known higher estimate), halt remaining arms. Known incomplete/refusal/malformed responses still consume their attempt and reported usage; no output repair. Validate text through existing direct final-state parser or Python AST preflight; never execute candidate or return evaluation feedback. Synthetic response fixtures only; all real provider receipt fields and charges remain unverified.

24/24 targeted tests PASS (5.739s) including existing common runner and candidate contract. Positive fake receipt, incomplete/refusal/malformed/multiple or unexpected outputs, output byte cap, wrong snapshot, duplicate ID, usage inconsistency, missing receipt, timeout, order/attempt cap and immutable shared source checks. No model calls, official scores or external source transfer.

Reproduce:
    $tp=(python -c 'import sys; print(sys.executable)')
    .\.venv\Scripts\python.exe -m src.runner.own_pilot_protocol_candidate --tokenizer-python $tp --check-manifest configs/own_g3_pilot_proposed_v1.json
    .\.venv\Scripts\python.exe -m unittest -q tests.test_own_pilot_protocol_candidate tests.test_own_common_runner tests.test_three_arm_candidate_contract

## Live blockers / next

Implement durable live reservation and receipt reconciliation with crash/restart fail-closed semantics, actual provider transport and exact preflight count binding. Existing dry-run SQLite ledger remains explicitly synthetic. Verify model-generated Python path separately; existing common runner only allows the exact developer control, and this module does not broaden its permission. Model-generated XML execution and common evaluation require a separately reviewed adapter. Obtain explicit owner approval (model snapshot, maximum spend, OWN-only external transfer) and secure credential setup before any actual count or generation requests. No paid call is approved. Do not change original 36/108 candidate.
