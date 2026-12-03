# G3 — Object graph creation/deletion and mapped-resource controls (2026-11-27)

Issue #247 / Draft PR #250. Offline developer-authored controls only. Existing single Windows checkout. No model invocation, GT, external transfer or new dataset acquisition.

## Scope and actual implementation

Added `tests/test_object_graph_crud_controls.py` to exercise the existing standalone v3, Managed XML and independent Python paths. No new runtime language, general-purpose object CRUD compiler, or new benchmark scorer was introduced. The test-side XML authoring helpers are not model-callable tools. The whole-state arm is authored directly from source XML records, not converted from a native result or a Managed output. All three actual native results are evaluated using the existing comparator and, for the original public door case, the unchanged source-relative rubric.

### Owned straight wall

Manually author new v3 Wall and explicit profile, extrusion, placement, body, and containment resource records for a 4 m x 0.2 m x 3 m wall. Independently declare the same geometry in Managed XML and use the existing native Python reference recipe. Shared deterministic new GUID aligns identities for comparison; the three authoring paths are separate. All three native outputs match existing semantic/geometry comparator. Delete the authored wall and associated new resources by final-state XML, separately remove wall from Managed XML, and independently execute native deletion. All three outputs match the original native comparator; the whole-state result additionally matches the original complete entity graph fingerprint. This does not demonstrate a new generic high-level wall constructor: the full arm explicitly authored residual resource records.

### Previously exposed original door/opening deletion

DOR-DEL-DIR-A-001. Both source doors use the same native IfcRepresentationMap, with mapped detailed geometry. Resolve public instruction GUIDs. For whole-state XML, expand v3 to its lossless compact resource view, edit explicit relationship membership and remove the target Door/Opening, dependent relationships and their two property sets. Source-only reachability bookkeeping removes exclusively referenced non-root resources and preserves shared records. Re-lift edited XML into v3, compile via the existing narrow source-defect audit. This is developer-side XML state editing, not a model-facing command or deletion API; it is not a direct object-only high-level deletion. No native output is consulted for authoring. Independently delete the two projected elements in Managed XML, and run existing native Python deletion. All three outputs pass the unchanged native comparator and source-relative surrogate. The full arm removes 10 explicit roots and 24 exclusive resource records; complete graph XML 240261 -> 236295 bytes. Existing source findings remain unchanged. A bare deletion leaving unresolved native references is rejected. The regression also verifies the surviving shared representation map and its forward entity closure are unchanged in the full output. This is not a general orphan collector or proof of exhaustive resource equality across arms. Source-space-boundary cascade remains a declared surrogate policy, and opening has no direct original storey assignment. No official score.

### Original wall creation blocker — retain in denominator

WAL-CRE-SPA-A-003 source exact schema identifier is IFC4X3, not IFC4X3_ADD2 or IFC4. The full standalone importer/exporter currently rejects this version. Read-only native validation of the original also reports six findings (four IfcCurveBoundedPlane.InnerBoundaries and two IfcRelSpaceBoundary.RelatedBuildingElement). These are outside the previous narrowly scoped OwnerHistory exception. No schema alias, source repair, or exception extension introduced. Earlier Managed/native source-only controls still cover creation and two path joins, but the full comparison is blocked at source admission. Do not count this as a model failure or remove it from the frozen cohort.

## Reproduce

    .\.venv\Scripts\python.exe -m unittest -v tests.test_object_graph_crud_controls

All task authorship is developer-side offline calibration. No model execution, actual token/cost comparison, independent official evaluation, or broad schema/geometry coverage is demonstrated. The source rights/missing inputs and provider/budget gates remain unchanged. The public deletion v3 submission still far exceeds the prior 32768 byte cap. Next resolve exact IFC4X3 schema compatibility and independent source-defect comparison without weakening strict validation, then verify actual three-arm original wall creation and budget-compatible file editing semantics. Retain 36/108 draft unchanged.
