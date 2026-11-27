# G3 — Object-centric standalone graph v3 (2026-11-27)

Issue #247 / Draft PR #250. Offline engineering controls only. No new corpus, GT, provider or model call. Existing Windows checkout.

## Representation and fidelity

`src/runtime/standalone_object_graph.py` builds on compact v2, keeping every residual native entity explicit. The v3 root contains Objects (exact classes Wall, Slab, Column, Opening, Window, Door, Space) and Resources (all remaining v2 entities). The object's native identity and original native named attributes remain. Two fields may be lifted from resources:

- extrusionDepth: the depth of a single exclusively owned Body/SweptSolid IfcExtrudedAreaSolid with local vertical extrusion direction. Not a general world-space wall height or full shape description.
- localOrigin: three coordinates of an exclusively owned IfcCartesianPoint via IfcLocalPlacement and IfcAxis2Placement3D. Coordinates are in native length units relative to the parent frame; descendant placements can follow a moved parent.

The host recomputes structural bindings using the graph's native references. Shared representations, solids, placement origins and ambiguous chains are not lifted; missing, duplicate or ineligible lifted values are refused. The value is removed from its resource record rather than duplicated. All other native fields, including mapped geometry, remain explicit. v3 expands to canonical compact v2 without original IFC data; exact inverse equality is checked during export. Expansion delegates to existing strict native reconstruction or narrowly scoped source-defect-aware audit. The original IFC in the latter is used for audit only. Resources are part of the complete editable state, not an immutable opaque store: the high-level binding checks alone do not guarantee task-local edit scope or protect against every valid but unwanted native edit. No operation list, generated native API or external data dictionary.

## Actual measured reconstruction

| Input | v2 bytes | v3 bytes | Managed projection bytes | Object records | Lifted depth fields | Lifted origins | Residual records |
|---|---:|---:|---:|---:|---:|---:|---:|
| Own IFC4X3 | 11525 | 11592 | 1359 | 8 | 7 | 7 | 130 |
| WIN-UPD-DIR-A-002 | 266028 | 266021 | 4202 | 19 | 4 | 13 | 2814 |
| DOR-DEL-DIR-A-001 | 240252 | 240261 | 2947 | 13 | 3 | 7 | 2627 |

Exact v2 inverse, full native entity graph fingerprint and independent native parity passed for all three. The two original sources retain exactly three inherited schema findings and zero new findings under the existing narrow policy. Managed projection is source-backed and is not information-equivalent as a standalone document. Object v3 changes where users see parameters, not total graph information; measured size changes are negligible. Both real v3 documents still exceed the prior 32768-byte submission cap. No token or LLM usability measurement.

## Actual edit controls

1. Own wall extrusion 3.0 -> 3.3 m: manually edit v3 object field, separately edit Managed XML wall height, independently edit native Python. All three actual IFC outputs match the existing independent native geometry/relation comparator; v3 and native Python complete entity graph hashes match.
2. Previously exposed public WIN-UPD-DIR-A-002: resolve public instruction IDs and host-local displacement with existing public-prompt source bindings; directly edit v3 Opening.localOrigin, independently edit Managed Opening.offset, and call existing manual native reference. Three actual outputs pass unchanged source-relative surrogate and native comparator; full v3/native Python entity graph fingerprints match. No official score or hidden reference. This is developer-authored control, not an independent LLM trial. Whole v3 exceeds the planned submission budget; offline result is not evidence of budget-compatible model execution.
3. Negative controls: missing/duplicated/negative depth, invalid coordinate arity, hiding object in resources, unknown object, sharing representation/placement, nested operation, duplicate identity, excessive nested reference. No output committed on rejection. Temporary original removal tested for strict reconstruction.

Reproduce: `.\.venv\Scripts\python.exe -m unittest -v tests.test_standalone_object_graph` (5 tests with negative subcases). No original input modified. Scope remains limited: no general parametric high-level object CRUD, shared or mapped shape abstraction, native-world parameter conversion, full EXPRESS rule validation, or general D_FULL treatment. Source-defect policy may refuse legitimate edits of inherited defective relations.

## Next

Compare capability/size for additional independently edited tasks, including creation/deletion and shared/mapped geometry. A useful study must explicitly define whole-state vs managed-state representation and permitted observation/authoring budgets, not silently drop native residuals. Consider prospectively specified file-edit submission semantics, separately measuring initial observation and actual emitted edits, with equivalent authoring opportunity and fixed limits; no silent change to the frozen candidate budget. The 36/108 candidate remains unregistered; rights, missing inputs, independent scorer, selected model/tokenizer, paid approval and actual execution remain blocked.
