# G3 — Standalone IFC entity-graph XML prototype (2026-11-27)

Issue #247 / Draft PR #250. Existing Windows checkout only. No model or provider calls, new data acquisition, held-out references, original scorer, or official score.

## Actual capability

`src/runtime/standalone_ifc_graph.py` exports all explicit entities in the supported native schema, with stable STEP IDs, schema class and named forward attributes. XML values explicitly represent references, aggregates, typed IFC values, null, derived, Boolean, integer, real and text. No embedded opaque STEP payload, command list, source path or source file is required for reconstruction. Trusted importer creates new typed entities and resolves references in two passes, then checks IFC schema validation (EXPRESS rules disabled), duplicate GUIDs, exact typed-state export equality, and output re-open equality before exclusive atomic commit using the existing transaction utility. This is a whole-state format, not a source-delta API; independent edit-scope and task correctness checks are still required.

The exact tested schema identifiers are IFC4 and IFC4X3_ADD2. IFC2X3 and other schemas are refused. Structural/byte/depth/entity/ID quotas, closed grammar, DTD/non-UTF8/foreign nodes, missing required attributes, dangling references, invalid schema/types, duplicate identities and invalid numbers are fail-closed. No general support for all IFC constructs is asserted. Re-generated STEP file header is not preserved; this is entity-graph equivalence, not byte-for-byte preservation of the SPF container. The native parser/geometry safety boundary still requires trusted offline execution, not direct exposure to model code.

## Actual owned fixtures

| Fixture | Native IFC bytes | XML bytes | Explicit entities | Graph fingerprint and independent native parity |
| --- | ---: | ---: | ---: | --- |
| Existing synthetic IFC4X3 | 6665 | 37569 | 138 | PASS |
| Synthetic IFC4 hosted windows, metre/Y | 6000 | 32258 | 120 | PASS |
| Synthetic IFC4 hosted windows, millimetre/Y | 6099 | 32390 | 120 | PASS |

The first test removes the temporary source IFC before compiling from XML. Native wall extrusion height 3.0 -> 3.3 m is edited in XML, compared to an independently modified native IFC, and passes the same graph fingerprint and native geometry/relations check. Typed property create/update/delete and Unicode roundtrip are exercised. The six new tests pass, including multiple negative subcases.

## Actual previously inspected BIM-Edit inputs — NOT passed

Two existing source inputs (same previously inspected public-instruction controls; no reference/GT opened) were tested locally without editing or scoring. Source size cap for this small diagnostic was 500,000 bytes.

| Task | Original IFC bytes | Exported full XML bytes | Outcome |
| --- | ---: | ---: | --- |
| WIN-UPD-DIR-A-002 | 150487 | 617888 | BLOCKED: strict native schema validation |
| DOR-DEL-DIR-A-001 | 136436 | 554088 | BLOCKED: strict native schema validation |

Direct read-only validation of each original with the same IfcOpenShell validator (EXPRESS rules disabled) independently reports three schema errors associated with LastModifyingApplication. This establishes that the sources already have schema issues; it does not independently prove that the reconstructed graphs would contain *only* those same errors. No pass is granted, no source is repaired, no validator relaxation or source-specific exception is added. Future work should distinguish unchanged source defects from newly introduced defects using a prospectively specified, independently checked validation delta; retain strict safety controls and original inputs unchanged.

## Reproduce

```powershell
.\.venv\Scripts\python.exe -m unittest -v tests.test_standalone_ifc_graph
```

Original diagnostic uses existing verified source selectors `tools.verify_prompt_grounded_window_pair.verified_public_task_and_source()[1]` and `tools.verify_public_door_delete_gate.verified_public_source()[2]`, only for the two already exposed inputs. Export with `export_source`, reconstruct with `compile_standalone_graph` in a temporary directory, and separately validate original with `ifcopenshell.validate.validate(..., express_rules=False)`. Do not treat XML export as successful native reconstruction.

## Scientific constraints

The format is a low-level declarative IFC entity graph, not high-level BIXML or a final D_FULL treatment. XML size is a substantial obstacle: one owned small fixture and both public originals already exceed the prior 32768-byte response ceiling (the local prototype's 2 MB cap does not change the trial ceiling). The two original XML documents are about 18.9x and 16.9x that ceiling. These are measured bytes, not provider tokens. Actual model-visible authoring interface, efficiency, native task-edit fairness, independent evaluator, rights, missing assets, model budget, preregistration, and authorization remain blocked. No change to frozen 36/108-slot candidate, previous evidence, baseline compiler, or source IFCs. No claims of lossless universal IFC or LLM performance.
