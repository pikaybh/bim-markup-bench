# G3 — Pinned multi-source OWN CRUD isolation (2026-11-30)

Issue #247 / Draft PR #250; follow-up to 3f911bd. No paid calls, external corpus, new worker image, host service changes, or official scoring. The three OWN wall CRUD scenes remain the v2 prospective cohort (manifest SHA256 22e77d8df7f9a83cbd2a9447fe04e0db1b664f28fcf207239b52a7625e5e1a7b). Historical manifests and reports unchanged.

## Source-specific admission and separation

src/runner/own_crud_isolated_worker.py accepts a known task ID and the exact corresponding checked-in trusted developer script bytes and SHA256. It rejects unknown tasks, mismatched/modified scripts, manifest or evaluator drift. Sources are regenerated internally in fresh private directories; expected IFC source hashes must match the pinned cohort before execution. No caller-specified arbitrary source, image, command or output path in run_control. AST preflight is an additional rejection layer, not a sandbox. The original one-source worker and general untrusted execution block remain unchanged. This new admission does NOT authorize arbitrary or actual future model-generated Python. The code's internal Docker helpers are trusted host-controller code, not model-callable tools.

Actual Docker Desktop 28.3.2 Linux x86_64; immutable previously cached image sha256:2ce0d57dff6ea443c7f5ffffd29cf8b1b50a141b77574aae5ca4646f45f3a1ee. Existing fixed local endpoint, no pull or build. Candidate only receives read-only input and script directories, no GT, evaluator, credentials or other task source. Inspect before execution: exact image, command, host bind sources and destination inventory, allowlisted environment names, nonroot UID, network none, read-only root, dropped capabilities, no-new-privileges, no unconfined security option, bounded memory/CPU/PIDs/files/tmpfs/log and external bounded attach. Candidate output bounded by existing small IFC transport. Candidate container removed before separate grader creation. Grader only mounts original IFC, candidate IFC and trusted evaluator/parameters read-only, never candidate code. Same inspect policy and bounded execution; no writable output mount. Both containers removed. No candidate exec/import on host.

The previous independent evaluator's native grading functions were extracted into src/runner/own_crud_native_core.py (SHA256 a33c95eae894e4e8af17569fd053a7deaf8cb614c59c38bd5e9135d17e68d5a9). Same task conditions, tolerances, SET normalization, typed records, schema and geometry checks; existing wrapper continues verifying manifest/task/source. Core is mounted only into the separate Linux grader. Same independent grade then rechecked in a host subprocess; identical results. This is two executions of one grading algorithm, not independent algorithms. Candidate data are parsed by the host only for these trusted controls after isolated grading. A general model-generated-code path still needs reviewed admission and result-handling policy. Docker configuration checks are not a proof of absence of all sandbox escapes.

## Actual evidence

| Task | Candidate isolated run | Isolated grader | Host grade | Native result records |
|---|---|---|---|---:|
| OWN-CRUD-C-001 | PASS | PASS | PASS | 69 |
| OWN-CRUD-U-001 | PASS | PASS | PASS | 52 |
| OWN-CRUD-D-001 | PASS | PASS | PASS | 52 |

All three actual trusted controls ran through the existing pinned Docker image; no generated model code. Report from final run reports/g3_own_crud_isolated_controls_20261130.json SHA256 fe179dd0c2f96dde289a221e765a9489448c5e347f932800321df49075f6fdb8. Source/script/grade hashes verified, no residual matching CRUD containers. The first three-control engineering check and final report run both passed (separate developer controls, not LLM retries). New and old source/model manifests not altered. Native output bytes may differ on regeneration; semantic grading is authoritative.

21/21 targeted unit/regression tests PASS (13.728s), including four new admission tests: exact controls, wrong task, wrong script/hash/task pairing, wrong manifest/core pin; invalid requests blocked before Docker query. Previous nine offline developer control grades PASS again after core extraction; all six unchanged/collateral negative cases rejected. Compilation checks passed. No model calls or actual API cost.

Reproduce locally (trusted developer controls only):
    .\.venv\Scripts\python.exe -m unittest -q tests.test_own_crud_isolated_worker tests.test_own_common_runner tests.test_own_pilot_live_collection
    .\.venv\Scripts\python.exe -m tools.calibrate_own_crud_cohort
    .\.venv\Scripts\python.exe -m src.runner.own_crud_isolated_worker

## Remaining gates

Nine-slot actual collection still needs a prospective request/receipt manifest, cache-aware total reservation, explicit new budget authorization and verified one-run response custody. New-source execution is currently restricted to exact developer controls; actual collected Python must be reviewed and bound separately before any execution, without repairing submissions or silently discarding failures. Do not claim arbitrary source or Python support, runtime comparability, representative samples, official scores or expanded paid authorization. The historical original 36/108 plan, rights, scorer and source gates remain unchanged.
