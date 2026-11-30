# G3 — Prospective OWN wall CRUD cohort and offline control evidence (2026-11-30)

Issue #247 / Draft PR #250. Follow-up to actual one-task Luna native evaluation at ae5ec91. Three new repository-authored artificial wall-only scenes, one create, one update and one delete task. No model responses obtained for the new tasks, no external assets, no paid inference, no official score. These are a developmental cohort candidate, not a representative benchmark, blinded or certified held-out corpus. No change to the historic original BIM-Edit 36/108 plan.

## Prospectively specified sources and observations

The source generator uses separate deterministic GUID namespaces per case, simple metre-unit straight walls and their native placement, geometry and storey containment. The three scenes are Annex, Studio and Workshop. The task prompts, dimensions and order were set before the control results. All existing resources are explicit in D_FULL; D_MANAGED is a source-backed partial projection. Each arm receives the same five complete source/reference texts via the previous static packet. The separate task specification and grading code are not model observations. This is not a guarantee of future provider-training absence or blindness to these synthetic cases; the local task design and controls are exposed to the developers.

| Case | Operation | Source bytes | cl100k input range | o200k input range |
|---|---|---:|---:|---:|
| OWN-CRUD-C-001 | New freestanding wall | 2807 | 6588–6607 | 6527–6545 |
| OWN-CRUD-U-001 | West Screen height 2.4→2.85m | 2812 | 6558–6577 | 6498–6516 |
| OWN-CRUD-D-001 | Delete Temporary Partition | 3558 | 7560–7575 | 7498–7512 |

All 9 rendered static packet counts fit the 20k input cap on both cached reference encodings. These are local packet counts, not full provider message framing or actual provider counts. Each arm appears at each ordinal once, but order and operation are confounded in a one-case-per-operation cohort; not a balanced statistical experiment.

Initial v1 candidate failed byte-identical replay due to nondeterministic order of IFC SET attributes (unit assignments; containment also canonicalized defensively). Historical failed v1 manifest preserved SHA256 0000a29d75ab8ae165630c1f9533c595c54cf1aa12006820eb631f4328b0f084. Sorted units and containment membership by STEP ID before serialization, unchanged task specs, dimensions, GUID derivation and operations. Corrected v2 manifest configs/own_g3_wall_crud_cohort_candidate_v2.json SHA256 22e77d8df7f9a83cbd2a9447fe04e0db1b664f28fcf207239b52a7625e5e1a7b, generated and byte-identically reproduced in independent Python processes before controls. Generated native source files are temporary, not committed. Historical v1 is not an executable active candidate.

## Independent IFC evaluator

The evaluator reads only the pinned generated source, candidate IFC and frozen task parameters. No compiler result or model answer is used as the grading reference. IFC4X3_ADD2 schema validation; exact typed surviving-record preservation (STEP IDs required for this narrow calibration), normalization only of known SET attributes. Update permits one Depth value change and checks the resulting world box. Delete checks the exact removal closure of target and exclusively owned resources, preserves shared records and existing containment identity, and rejects extra removal or retained exclusive resources. Create requires precisely one new root IfcWall, fresh GlobalId, existing native records unchanged except the existing containment membership, no unrelated newly added records, one swept-solid representation, exact world corner geometry within 1e-6 m, volume within 1e-6 m3 and twelve triangles. New wall name and numeric IDs are not frozen by the public task. New resource graphs can differ, so create is not asserted to have exact cross-arm graph equality. This is a narrow source-relative surrogate, not a universal IFC graph equivalence oracle, official benchmark scorer, or formal proof of mesh equivalence for arbitrary geometry.

## Actual offline developer controls

| Case | D_FULL | D_MANAGED | Trusted native reference |
|---|---|---|---|
| Create | PASS (67 records) | PASS (69 records) | PASS (69 records) |
| Update | PASS (52 records) | PASS (52 records) | PASS (52 records) |
| Delete | PASS (52 records) | PASS (52 records) | PASS (52 records) |

The six XML controls were authored independently as declarative final document edits, serialized into the literal one-shot envelope and compiled through the existing adapter. The three native controls used the existing trusted developer IfcOpenShell reference authoring function on the host; **no model-generated Python executed**, no new-source Docker admission. The same separate-process evaluator independently checked each result. D_FULL/D_MANAGED envelope bytes for create 1755/308, update 334/347, delete 350/148. These are developer controls, not model token performance measurements. Unchanged and valid collateral building-name mutation rejected for every case (6/6 negatives); source hashes unchanged. Create resource counts differ without violating task requirements. Result IFC byte hashes can differ across runs due to native headers. No repeated model calls or paid budget approval.

Actual report reports/g3_own_wall_crud_candidate_controls_20261130.json SHA256 f0293c2995ad478fa9cb3eeb51cd0dfb02df7a8d9115741f53731cd3b205bb88. 9/9 developer control grades PASS; 6/6 independent negative checks rejected.

Reproduce (no provider access):
    $tp=(python -c 'import sys; print(sys.executable)')
    .\.venv\Scripts\python.exe -m tools.own_crud_cohort_candidate --tokenizer-python $tp
    .\.venv\Scripts\python.exe -m tools.calibrate_own_crud_cohort

## Next gates

New source-specific worker admission must be prospectively reviewed without providing evaluation/GT or credentials to candidates; the previous pinned OWN worker only handles the original wall-height task. Design a common isolated output transport and independent evaluation, then measure full serialized requests and actual provider preflight under separately authorized budget. Current scope is all wall-only, three small cases and no live outputs, not statistical generalization. Preserve original full benchmark rights/scorer and source gates; no external downloads or paid inference under the consumed three-call approval.
