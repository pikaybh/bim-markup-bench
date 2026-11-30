# G3 — OWN three-arm common runner calibration (2026-11-30)

Issue #247 / Draft PR #250. Fixed repository-owned synthetic wall height task only. Offline developer-authored envelopes, not LLM trials, external BIM-Edit execution, or preregistration. Existing 36-task/108-slot contract, source rights, scorer and budgets unchanged.

## Common runner and evaluator

Added src/runner/own_common_runner.py. The fixed OWN input SHA256 is 10d57d3eeb6e50fb51493b03d7cb508d57eadeb76719afaeb71fa6658c3ecf58. Each arm receives the exact same complete five source/reference texts (full.xml, managed.xml, original input.ifc, language.md and python.md), task instruction, catalog and source SHA. Target differs: full or managed XML state, or blank Python script. Because this small OWN input fits the reference budget, this calibration uses a static one-shot packet, no source reads/search or deferred references. Shared observation hash 357d8f706be9aba8b4d2e79709f92dff6664e1dff4b34d06743a2622319e6ace. No output/reference IFC or control envelope is inserted into a packet.

Trusted host measures entire serialized input and entire submitted envelope with the prior exact cached cl100k_base/o200k_base fingerprints, verifies measured text hashes and sizes, and admits both input <=20000, output <=6000, envelope <=32768 UTF-8 bytes, one attempt, zero feedback. Only this fixed OWN source can be used; private per-arm staged results; existing exclusive publication. A local 180s admission deadline includes submission/compile/evaluate (not host preparation or tokenizer measurement); direct native compilation is not an interruptible worker. Native Python has the existing stricter 15s candidate worker timeout and requires the fixed cached worker image. No claim of matched runtime/hardware or end-to-end model timing.

Both declarative routes use existing OfflineDeclarativeDocument, reconstruct and compile their complete edited XML state. I_NATIVE uses the same envelope, AST preflight, and admits only the exact trusted developer script for this task; invokes the existing isolated OWN worker if the local image/engine admission passes. No new arbitrary code or host Python execution path. Native worker's existing isolation checks and separate graders remain in force; the common evaluator is an additional same-rule check on all three routes. No provider, live model, or external task authorized.

Independent evaluator src/runner/own_common_evaluator.py runs in a separate trusted process on source/result IFC only, not candidate code or compiler. Checks exact source pin, native schema identifier, entire native typed graph including entity IDs, references, aggregate members, scalar types and exact binary64 floats, with only the specified North Wall swept-solid Depth 3.0 -> 3.3 allowed; native schema validator zero findings. The separately generated repository OWN expected-height IFC has different root identities, so it is not used as an exact graph reference; this is an explicit source-relative surrogate, not official geometry/benchmark scoring. A valid but wrong height or extra attribute edit on the same solid must fail. Output is published only after common grading and source/deadline recheck, without overwrite.

## Actual local calibration

Reference tokenizer tiktoken 0.8.0, exact prior encoding hashes. Both XML arms passed all native checks, 138 entities, IFC4X3_ADD2. Both source-preserving output graphs contain only the requested typed attribute change. Native Python envelope accepted and syntax passed, but current Windows Docker Linux engine endpoint is missing: BLOCKED_LOCAL_DOCKER_ENGINE_UNAVAILABLE. No container created, image pulled, service started or host candidate executed. No substitution of mock/host output for the blocked imperative result.

| Arm | cl100k input/output | o200k input/output | Envelope bytes | Execution/common grade |
|---|---:|---:|---:|---|
| D_FULL | 11807 / 132 | 11704 / 133 | 331 | PASS |
| D_MANAGED | 11814 / 158 | 11710 / 160 | 341 | PASS |
| I_NATIVE | 11827 / 152 | 11723 / 150 | 453 | BLOCKED (preflight only) |

Report reports/g3_own_common_runner_calibration_20261130.json; SHA256 96251f32d39e7bce4ffb8a65352830a2347d58ba9c74f76acbbaa4a521939de6. Aggregate counts and hashes only; temporary native artifacts not committed. Timing and native file header timestamps may vary between runs, so report is evidence of actual run, not a byte-identical replay claim.

## Verification and reproduce

    .\.venv\Scripts\python.exe -m unittest -q tests.test_own_common_runner tests.test_compact_source_access_candidate tests.test_literal_source_search_candidate tests.test_matched_source_access_candidate tests.test_one_shot_text_transport tests.test_three_arm_candidate_contract
    $tp=(python -c 'import sys; print(sys.executable)')
    $out=Join-Path $env:TEMP ('own-common-'+[guid]::NewGuid())
    .\.venv\Scripts\python.exe -m src.runner.own_common_runner --tokenizer-python $tp --output-folder $out

CLI exit 2 indicates partial/blocked; 0 only when all three actual common evaluations pass. Unit-only mock counters exercise budget boundaries and mocked unavailable Docker admission verifies no worker call; these are not reference tokenizer or OS execution evidence. Real run above used the cached tokenizer and real local Docker read-only admission. Negative cases include invalid envelopes, budgets, valid wrong XML edit, extra solid attribute edit, unapproved Python and exclusive result publication.

## Next

Restore existing local Docker Desktop Linux engine through normal workstation operation; verify exact pinned image and isolation, then rerun actual I_NATIVE path and common evaluator before claiming complete three-arm execution. No service change performed. The new runner is only one owned task and static packet, not yet the common multi-request evaluator on all tasks. Public input token/retrieval coverage, model-specific framing/usage receipts, prospective registration, rights/missing assets, official scorer and paid approval remain unresolved. No model calls, official tasks scored, or new original case exposure.
