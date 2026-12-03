# G3 — Prospective reference/transport factorial: offline durable collection (2026-12-01 KST)

Issue #247 / Draft PR #250. Follow-up to e3c06bf. This is an intercepted-SDK engineering rehearsal only. No provider calls, real charges, generated-code execution, official benchmark score, or live collection authorization.

## Frozen inputs and transport-aware admission

The separate collector in tools/reference_transport_collection.py binds all 144 slots to the frozen 12-task manifest SHA256 ad484d3b872fe3a1ff77696fb9356a1f1b5caffac357ca805c9433d8daad368f and isolated control report SHA256 3fe6e593ee9ceb078b748c056a1eab646615c9e36abf50eb49fc1b83fb746309. It verifies source, base, reference and generation/count request hashes, order and model policy before dispatch. Receipt validation selects line or exact transport from the frozen slot; the original response and submission bytes remain bound. No output repair or candidate execution. The existing durable SQLite state machine and count/generation settlement are reused without changing historical modules or artifacts. Separate 144-slot policy and $1.20 hypothetical cap; $1.08 initial reserve (144 x $0.0075). No actual spend authority.

Usage is checked before text admission, including model, tier, unique response identity, input count, token caps and supported cache accounting. Unknown usage or dispatch blocks continuation and retains its reserve. Known rejected/incomplete text is accounted without being treated as accepted. Receipt replay checks body hashes, state/order, count identity, recorded cost and duplicate response IDs. In-process validation cache is keyed by slot/count/body SHA; reopen recomputes validation. No automatic retry. A mock transport is mandatory; the module has no live dispatch adapter.

## Verified full rehearsal

Actual local process exit 0, remote wall 89.163 s. All 144 mock slots settled, with exactly 144 intercepted input-count requests and 144 intercepted generation requests in the frozen order (288 total). Reopened after slots 48, 96 and 144; calling next after completion sent no additional request. All 144 count and response artifact records exist with distinct response identities.

| Mock fixture outcome | Slots |
|---|---:|
| Valid developer-authored text admitted, execution not authorized | 72 |
| Wrong transport rejected | 36 |
| Malformed envelope rejected | 24 |
| Incomplete response accounted | 12 |
| Unknown / blocked in full normal rehearsal | 0 |

Fixture policy intentionally assigns six tasks valid, three wrong transport, two malformed, one incomplete. These proportions are engineered, not LLM performance. Mock tokens fixed to 7000 input/300 output per slot, simulated cache use; hypothetical accounted cost $0.248400, remaining reserve zero. Actual provider charge unknown/not applicable; zero actual calls.

Report: reports/g3_reference_transport_mock_collection_20261201.json
SHA256 d55a852b1f39e3723c16aed9bbf26c06a5bbd03d1a6c91ddf6b0f60e4d1d6c29.
Verified report hash, exact manifest/control pins, all 144 receipts/count/response artifact rows, unique response hashes, total settlement and zero live calls. Report contains metadata and digests, not actual provider output.

## Fault verification

8/8 targeted tests passed (14.523 s). Tests cover line receipt parity with historical pricing and exact receipt validation, wrong-transport rejection, input over-cap (no generation), unsupported cache TTL, unknown generation timeout and reopen with no replay, duplicate response ID, receipt tampering, in-flight reopen and wrong transport object rejection, staged source/request drift and response body tampering. IfcOpenShell dependency deprecation warning only. Initial inspection command was rejected by tool output-size minimum; no code or data change from that command. During implementation the collector was switched to the common base ledger because the old 36-slot subclass has a fixed $0.30 budget check; historical ledger was left intact.

Reproduce (full report is exclusive-write; run only on a fresh path if preserving the committed report):

    .\.venv\Scripts\python.exe -u -m unittest -v tests.test_reference_transport_collection
    .\.venv\Scripts\python.exe -u -m tests.test_reference_transport_collection --full

## Remaining gates

Separate live adapter with exclusive run marker, owner/route/price/expiry validation and one-use wire claims; verify independently before any real calls. The prior 36-slot approval does not authorize this run. Candidate execution remains separately gated. Future 144-slot actual collection and evaluation, then paired factorial analysis, not yet performed. Official external benchmark remains blocked by independent data rights and scorer provenance.
