# G3 — Managed projected XML native IFC equivalence controls (2026-11-27)

Issue #247 / Draft PR #250. Existing single Windows checkout. No Mac, paid model, provider, new dataset download, or original GT used.

## Scope

The existing v0.1 Building XML is an IFC-backed partial projection, NOT a native-complete or self-contained D_FULL. The new `src/runtime/managed_projected_state.py` implements a distinct compact submission variant of that SAME projection. Its final-state XML includes Elements and Relations; trusted runtime restores immutable Levels and original Building attributes from the SHA-verified source. Both source IFC hash and source projection hash are required. No command list or agent-side BIM API exists. Omission of previously managed elements has the same deletion semantics as the existing full projection; it is not a patch. This variant does not extend the compiler's supported mutation scope, nor activate the three-arm draft.

The existing parser/binder/compiler is reused, including atomic output commit, source preservation, stable-ID inference and unsupported-operation rejection. The compact format does not accept Level edits, unrecognized sections, nested commands, wrong source hashes or oversized submissions. The developer-only compaction helper verifies restored semantic digest equality. Its output ceiling is 32,768 UTF-8 bytes. The full and compact mutation reports may differ in diagnostic line numbers, not semantic mutation fields.

## Actual engineering controls

The test `tests/test_managed_projected_state.py` exercises independent hand-edited wall height and a wall creation on the existing self-authored IFC fixture, no-op byte preservation, wrong source anchors, missing/extra sections, command injection, invalid reference, changed Levels, DTD and size rejection and refusal to overwrite a result.

In addition it reuses the **three previously exposed** original BIM-Edit public-instruction controls via `run_first_pilot_preflight`. At the existing trusted compiler boundary it derives a compact document from each accepted full final-state XML, restores it and compiles a separate actual native IFC. The existing independent IFC checker verifies semantic parity between the two direct outputs. The same existing source-relative surrogate grades full direct, compact direct and independent manual Python outputs. These are post-hoc developer controls, not independent model responses or a blinded official benchmark.

| Original public task | Full final XML bytes | Compact final XML bytes | Native result |
| --- | ---: | ---: | --- |
| WIN-UPD-DIR-A-002 | 4484 | 4202 | Window/opening movement |
| WAL-CRE-SPA-A-003 | 3010 | 2798 | Wall creation and two path connections |
| DOR-DEL-DIR-A-001 | 2899 | 2675 | Hosted door/opening deletion |

All 3 compact outputs pass the same existing surrogate as the 6 full/imperative controls, and the three full/compact pairs match native IFC checker categories. Source files remain unchanged. Byte savings reflect both formatting and removal of immutable context; not actual provider token savings. The compact submissions in these 3 cases are derived from the same accepted full state, not independently authored model responses.

## Reproduce

```powershell
.\.venv\Scripts\python.exe -m unittest -v tests.test_managed_projected_state
```

Eight tests passed on 2026-11-27, including actual three-case native recompilation. Initial test assertions compared diagnostic source line numbers; they were corrected to compare all semantic mutation fields plus independent native IFC parity, rather than treating source-layout differences as semantic failures.

## Remaining gates

Original 36 candidate tasks and 108-slot draft unchanged. The new compact submission variant does not prove a native-complete D_FULL, general IFC feature coverage, representation-only causal isolation, actual provider token/cost savings, real model execution/feedback parity, unseen source lineage, per-file rights, or official scoring. The earlier three-arm candidate remains unregistered and nonrunnable. All 36 task rows stay in the denominator. No original scorer/GT, source IFC, or prior frozen evidence changed.
