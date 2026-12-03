# G3 — Corrected GPT-6 Luna configuration and existing credential binding (2026-11-30)

Issue #247 / Draft PR #250. The prior GPT-5.4 mini proposal was inconsistent with the existing operator-configured model. The previous proposal and its historical evidence are retained, not overwritten. No new paid inference or IFC transfer.

## Actual authentication and prior evidence

The Git-ignored repository .env already contained OPENAI_API_KEY and OPENAI_MODEL=gpt-6-luna. The previous checks incorrectly considered only process environment variables and introduced a redundant credential variable. On 2026-11-30, the existing key was used for one real, non-generating OpenAI model metadata GET; returned model ID gpt-6-luna exactly matched configuration. No key value, prompts, IFC data or response text disclosed. This verifies model access, not generation or input-count endpoint compatibility.

Historical P0 actual two-call Luna replay and original BIBIMBAP Luna trials are documented in docs/P0_GPT6_LUNA_REPLAY_RESULTS_20261112.md and docs/protocol/bibimbap_original45_luna_full_cohort_20261112.md. This pilot is not the first-ever real Luna experiment. The earlier $1 authorizations were limited to those already executed experiments; do not reuse their approval for this separate three-arm protocol.

## Correction

- Active proposed protocol: OWN-G3-PILOT-LUNA-PROPOSED-V2; exact operator-configured model ID gpt-6-luna (not represented as a dated snapshot).
- Standard short-context rates reviewed on 2026-11-30 against https://developers.openai.com/api/docs/models/gpt-6-luna: $0.10/M input, $0.50/M output. Existing caps 20k input and 6k output per arm; three in-cap standard generations estimate at most $0.015. Proposed token cap $0.02, approved spend remains zero. Other charges and actual invoice not covered by this estimate.
- New immutable proposal configs/own_g3_pilot_luna_proposed_v2.json SHA256 d920f8e7e82dcb18db2b2d17422ac316387aecf01555a4f23836ea391c8cd53b; original v1 proposal unchanged. All prompt contents, ordering, reasoning setting, source pin, and experimental token limits remain unchanged, except request model field and budget accounting. No change to frozen original 36/108 candidate.
- Collector now reads the existing .env directly, without a new key variable or modifying user secrets. Exact model match before client initialization; conflicting environment model/organization/project rejected. Uses explicitly resolved optional organization/project routing, or the existing key's default project when absent; fixed official HTTPS API endpoint only. No secret values persisted in source, approvals, snapshots or logs. Rechecks credentials before request. Separate v2 run directory and policy. Old ledger/approval incompatible, no migration or retry.
- New example approval configs/own_g3_pilot_luna_approval.example.json is deliberately unapproved. No actual approval or live database created. Collection only; real model-generated Python execution remains a separate gate.

## Verification

Actual metadata GET PASS, zero generation or input-count requests. Corrected zero-network collector preflight: model/key valid, SDK and proposal verified; approval absent and live DB absent. Focused protocol/durable/live/artifact regression: 27 tests, 26 PASS and 1 Docker integration opt-in skipped (17.872s). The default-key routing test intercepted actual SDK HTTP requests and verified absent routing headers; model mismatch rejected. Initial failure exposed SDK empty ambient org/project header fallback, corrected and rerun. No repeat of the prior developer Docker experiment in this correction.

Reproduce local checks:
    .\.venv\Scripts\python.exe -m src.runner.own_pilot_live_collection
    .\.venv\Scripts\python.exe -u -m unittest -q tests.test_own_pilot_protocol_candidate tests.test_own_pilot_durable_transport tests.test_own_pilot_live_collection tests.test_own_pilot_artifact_evaluation

Once explicit owner authorization of this specific Luna OWN pilot and its budget is recorded, use existing credentials; no new API key or organization/project configuration is necessary. Review actual count and non-token charges, preserve the unique run ledger. Do not claim generation success from metadata authentication. No original source/GT transfer, official scores or paid requests made here.
