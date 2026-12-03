# External BIM-Edit failure attribution — frozen 11-task cohort (2026-12-01)

Issue #247 / PR #250. Preserve original first-attempt outcomes. Diagnostic only; no provider calls, no new model samples, no repairs and no rescoring. Aggregate report SHA e25cf0d03cc3a531d062f3fab2c4516390214d31b3aea7dd7977040137c5dab9 remains unchanged.

## Actual diagnostics

All 33 original receipt bodies were read from the two private SQLite ledgers and checked against frozen count, request, response and submission hashes. Original source and report hashes verified before/after. Reproduced 14 rejected submissions and 8 rejected XML compilations in independent fresh diagnostic paths. The four unresolved native attempts were run once each for diagnosis, with the original reviewed source and script SHA, same pinned worker, 15 s wall bound, prestart isolation checks, read-only mounts, no network, no GT or credentials, bounded stdout/stderr and verified cleanup. Private diagnostic traces saved separately; no candidate result graded and no old outcome changed.

| Arm | Failure attribution |
| --- | --- |
| D_FULL | 7 submission rejections (1 Objects/Resources rule, 2 missing/ineligible geometry fields, 3 missing compact attributes, 1 visible-anchor rejection); 4 compilation rejections. Each of those 4 sources fails the exact same strict compiler even unedited (same exception digest). |
| D_MANAGED | 5 submission rejections (2 invalid edit lists, 3 unresolved XML key references); 4 compiler rejections: door creation limited to standalone wall creation, room create/update not matching narrow space-partition contract (2), room removal not matching narrow single-space deletion contract (1). 2 existing strict passes unchanged. |
| I_NATIVE | 2 static safety rejections for dynamic IFC attribute access; 4 unresolved executions reproduced exit code 1: 2 incorrect profile.add_parameterized_profile arguments (profile and XDim respectively), 1 import of absent ifcopenshell.api.void, 1 reference to ContainedInStructure on an IfcSpace. 5 original native grades unchanged. |

The worker uses a 256 KiB export cap inherited from OWN; it did not cause any of the four observed failures. The original evaluator discarded stderr and the exact exception detail, hence its original unresolved classification. These diagnostic reruns provide evidence of API errors under the pinned environment; do not silently reclassify the frozen first-attempt data. The existing diagnostic classifier intentionally retains broad OTHER categories for some errors; this note records the more specific verified private messages without exporting sensitive content.

## Source-only strict round-trip control

Nine exact distinct original IFC hashes (all 11 tasks, no target data) validated by the existing IfcOpenShell native validator with express_rules=False; 0/9 clean. Every unmodified source graph failed strict round-trip compilation. Native validation findings: IfcOwnerHistory.LastModifyingApplication (19), IfcRelAssociatesClassification.RelatedObjects (5), IfcCurveBoundedPlane.InnerBoundaries required null (10). Seven sources IFC4X3_ADD2, two IFC4X3. The first two categories are recorded as native-validator-other, not independently established as all the same error class. Two sources with required null fail reconstruction, seven fail strict native validation. Do not claim that every possible model-generated candidate would necessarily fail, or that all source defects are semantically harmless. The 0/11 D_FULL outcome is confounded by the current source-admission/compiler behavior. Strict full graph imports reject inherited defects rather than preserving exact source-local findings. There is already a narrow source-delta path for explicitly supported inherited IFC4X3 findings, but it was not used by this experimental arm and does not constitute general external-model support.

## Priority after this diagnostic

1. Establish prospective source-bound, no-op/delta reconstruction and validation across all original sources: preserve exact inherited findings only when unaffected; reject new, worsened, untraceable defects. Do not silently normalize source or relax all validation. No retroactive score changes.
2. Generalize managed XML native creation and space/topology edits only where supported by a clear declarative state contract; distinguish model key-reference/edit-list failure from actual unsupported edit signatures. Validate source-only controls before new LLM calls.
3. Version-pin Python API guidance and persist bounded diagnostic outcomes; use the same isolated runtime and a fair common information budget. Do not remove sandbox restrictions to boost scores. Address exporter cap prospectively if larger external tasks require it.
4. Only then freeze a new external protocol; keep all original failed responses and score history. No additional paid call justified by current diagnostics alone.

## Evidence

- reports/external_bim_edit_11_failure_diagnostic_20261201.json SHA e9651725bdfc27193c5293a88001b7f3ed2b989f532c9c532dca7f5b05bd8bf8
- reports/external_bim_edit_11_source_roundtrip_20261201.json SHA 43bcb5560ec9ba6c61d1d800d7cf0e0e52c875c19a9dcaf6099efd7767204d68
- Private bounded raw diagnostic errors/traces and per-slot hashes: LOCALAPPDATA/bim-markup-bench-external-bim-edit-11-task-v1/failure-diagnostic-v1. No raw provider responses, IFCs, GT or scripts committed. Diagnostic paths are exclusive; do not rerun them over existing evidence. No original scores or production code changed.
