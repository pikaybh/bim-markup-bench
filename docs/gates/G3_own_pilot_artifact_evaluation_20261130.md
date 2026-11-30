# G3 — OWN mock response artifact binding and common evaluation (2026-11-30)

Issue #247 / Draft PR #250. Follow-up to 5afc83a. Actual local IFC compilation and isolated trusted developer-code execution from MOCK SDK HTTP responses, NOT an actual model trial or permission for arbitrary generated Python. No provider connection, real billing, external source transfer, official scoring or change to the historical frozen 36-task/108-slot candidate.

## Response and evaluation binding

The local rehearsal ledger now uses an explicitly versioned OFFLINE_SDK_MOCK_HTTP_ARTIFACT_V2 policy. Old rehearsal DBs fail policy matching; no silent migration. Bounded generation HTTP response bytes (up to 1 MiB) are persisted in the same SQLite transaction as their receipt and settlement, with exact response-body hash and frozen request hash. The raw body includes mock output and is stored locally in the private rehearsal database, not committed or included in snapshot output. Malformed bounded bodies are retained when settlement reaches that stage; transport failures/oversized bodies may have no response artifact and retain the previous unknown/in-flight reservation. Raw response JSON uses strict duplicate-key and integer bounds, including support for ordinary ten-digit epoch timestamps. The original proposed request manifest SHA256 remains 5e892a3abd3161cbcd769db564324c86d8d073a16f94a21a3a621669b360fdd7.

Artifact evaluation replays the stored response receipt and compares response ID hash, exact submission bytes/hash and reconstructed final text hash before claiming evaluation. The evaluation claim is committed before native compilation/worker execution. Reopen of an in-flight or completed evaluation cannot re-execute it; no automatic repair or retry. Only PASS outputs with common independent grade and matching result hash are committed as bounded IFC bytes (<=256 KiB) with their response/evaluation report. Wrong but syntactically valid results are rejected; blocked Python produces no graded IFC. Re-export checks the source, receipt, submission, final-state, evaluation report and native result hashes again. Publication uses a same-directory staged write, fsync and exclusive hard link, no overwrite. Snapshots expose artifact hashes, sizes and states only. These are integrity checks in a trusted local DB, not tamper-proof storage against a privileged DB/host attacker.

## Actual controls

All three arms used the same fixed repository-owned synthetic wall-height task and mock HTTP transport. Both XML arms use the existing complete-state compiler and exact independent evaluator. The native branch allows only the two exact developer-authored controls (original and a distinct alternate script); arbitrary model-generated code remains disallowed. The alternate script uses normal IFC name selection and nested representation iteration; it executes only in the existing pinned OWN-only isolated Docker worker with its host/container grading, followed by the common exact evaluator. No submitted code runs on the host. Docker Linux engine 28.3.2, pinned worker image unchanged. The preflight is not itself a security sandbox.

Final actual integration run: D_MANAGED, I_NATIVE (alternate), D_FULL all PASS. Reopened exported IFCs contain exactly equal 138 typed native records, only target wall Depth changes 3.0 to 3.3. Final reconstructed text SHA256:
- D_MANAGED 0e6bdd37d4ef2aa4b1ae623cde4ab11c5cfad6629dcd4b7bfbdf6ec223d8a5da
- I_NATIVE 0158330d9f1fac1da60d3a4807118fa2a288569c577a6a4a1b9c6898b912e427
- D_FULL 3f7100a11ebc72198ccf7a0a4b6dea57abd6c0f352a34086c765eaaea163ddfa

Final run IFC byte hashes:
- D_MANAGED c30fee1b2900ab0c8c3f17d846850acd189a717c1558689290cdb1e1fa4b5cdd
- I_NATIVE 0846754c5cc8b5b7c86c7b1bf0d33b4b5d48b7055dda5346e5c58106711c6cd9
- D_FULL 0aac59e5d3d1b9ab6f087e86bb93c8f1660a89b5febbeff60d5a66d37fc7dfef

Native header bytes may differ between runs; typed graph parity is the substantive control. No matching OWN experiment containers remain. Temporary databases/results are not committed. No actual provider charge or token receipt; fake accounting still $0.0324 per three-arm rehearsal.

## Verification

Final 51/51 targeted regression tests PASS (27.176s), with actual Docker control enabled, including prior 45 tests and six artifact tests. Negative coverage: raw body/receipt corruption, corrupted result/report, invalid response, previously claimed evaluation, valid wrong XML height, noncontrol Python, export without grade, duplicate publication. Python compile checks PASS; frozen manifest hash unchanged.

Reproduce:
    $env:OWN_ACTUAL_DOCKER_CONTROL='1'
    .\.venv\Scripts\python.exe -u -m unittest -q tests.test_own_pilot_artifact_evaluation tests.test_own_pilot_durable_transport tests.test_own_pilot_protocol_candidate tests.test_own_common_runner tests.test_three_arm_candidate_contract tests.test_durable_budget_dryrun

## Remaining gates

No live transport exists. Need an approved unique run identity, model/budget/OWN-only transfer authorization, secure API authentication, actual provider input-count/usage and billing reconciliation, plus explicit reviewed model-generated Python isolation admission. The existing alternate-control allowlist is intentionally not a general generated-code admission gate. For real responses, design access control/retention for raw artifacts and record engine unsupported, invalid model output, runtime failure and grade failure separately. One owned synthetic task is not the original benchmark; no statistical or official performance conclusion. Existing historical plan, source/rights/official-scorer gates unchanged.
