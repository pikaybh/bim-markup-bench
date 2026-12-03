# P1 external managed Space dependency extension — 2026-12-01

Issue #247 / draft PR #250; continuation of 7160132. Prospective engineering controls, not new model results or historical rescoring. No provider requests or ground truth access.

## Scope

Extend only the new managed compiler in src/runtime/external_managed_state.py via src/runtime/external_space_dependencies.py. The existing complete ManagedState grammar, binder, source hash, exact native record delta, schema finding comparison, staged commit and full reprojection gate remain. No task-specific host GUID or answer coordinates in runtime.

- Existing Space deletion: exactly one removed Space and its incident projected storey/boundary edges; classify original native dependencies independently. Detach only target membership in storey aggregation, type and property definitions; delete exclusively owned empty relation and property definition when safe, preserve shared resources and all original SpaceTypes. Remove target-owned first-level IfcRelSpaceBoundary relationships including opaque unprojected endpoints and exclusively owned connection geometry. Refuse external inverse references, second-level/corresponding boundaries, contained/dependent products and unknown relations. Remove or detach target representation from ordinary presentation layer; preserve other assigned items. Compute private forward closure with inverse-reference fixpoint; never remove source shared placement ancestors, contexts, units or OwnerHistory.
- Existing cuboid resize: only original boundary-free single swept-solid room with no dependent products, supported type without Psets/representation maps, narrow source property names Reference and IsExternal, ordinary representation layers. Preserve existing metadata and layer identity. No proof that IsExternal is semantically correct after arbitrary geometric edits; no surrounding-room/topology oracle. Geometry-dependent or unknown property sets are refused.
- Qto_SpaceBaseQuantities: exclusively owned definitions and quantities, explicit SI project units, no explicit quantity unit or formula. GrossFloorArea, GrossVolume, Height only, and require original values already match original cuboid dimensions; recalculate only changed values. Reject shared/inconsistent/unsupported definitions. Does not infer gross/net semantics from arbitrary source records.
- Shared or styled body items, multiple geometry items and unverified dependent placements fail closed. P0 defect keys remain unchanged or are removed with explicitly deleted target-owned geometry; no new/changed finding allowed. The complete projected graph and native original record delta must match after reopen.

## Verified controls

Source-only first eligible projected Space without dependent/contained products, not task instructions or author answers. External source SHA prefixes and actual measured outcomes:

| source | edit | boundaries removed | old records removed | old records changed | new records | result |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 2b717cd6c3d9 | delete | 5 | 54 | 2 | 0 | PASS |
| 4edfd5c016bf | delete | 8 | 85 | 2 | 0 | PASS |
| ea1a4dcb18c6 | delete | 9 | 94 | 2 | 0 | PASS |
| 88de67de1f28 | height change | 0 | 9 | 2 | 16 | PASS |

All other native boundaries compared exactly, all SpaceTypes preserved, exact product inventory except target, zero introduced/changed native findings. Resize preserves original property and type relation records and layer link. Separate source-derived control adds three verified QTO records to a temporary copy of 88de67de1f28 and verifies all three recomputed values independently; 5 old records changed, 9 removed, 16 added, zero introduced/changed findings. This is not a task result; temporary QTO control GUIDs are not fixed across reruns. Negative controls reject inconsistent/shared QTO, boundary-bearing resize, and contained-product deletion. Initial negative test mistakenly chose a source with an opaque dependent room, yielding StopIteration; corrected to projected dependent room in bc30a74d2fa7, then tightened single private body item guard. Final 11/11 tests pass (41.923s): python -m unittest -q tests.test_external_space_dependencies tests.test_external_managed_state tests.test_external_bim_edit_11_actual. Existing first-attempt report verified unchanged.

## Residual and next priority

P1 expanded, still partial: general resize/partition/merge with explicit boundary surfaces, topology reconciliation including opaque boundaries and adjacent rooms, contained-object transfer, complex types and QTO semantics are unimplemented. Do not claim that the original failed tasks now pass or that all projected/opaque room semantics are preserved for arbitrary edits. No model/target evidence used to tune source-only controls. Before a new paid experiment, freeze capability manifest and independently validate P1 topology coverage or explicitly exclude unsupported capabilities prospectively; P2 installed-version Python API guidance and P3 durable diagnostics remain. No changes to Xim/BIXML product, main or worktree topology.
