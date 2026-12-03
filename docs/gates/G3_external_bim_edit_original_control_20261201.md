# Original BIM-Edit task: managed XML / native developer control — 2026-12-01

This is an actual original external IFC edit, not another OWN synthetic experiment. **Non-LLM engineering control, not a new external LLM performance result.** Issue #247 / Draft PR #250.

Original benchmark `BIM-Edit/BIM-Edit-Tasks` pinned revision 2dc6462bfab145ddf81b43e9954322855b8443dc; models 0ae510bd21865def4e2c6145c1244f01a1e3bcb9. Of the existing 36 candidate tasks, 30 input paths exist locally. Select one by smallest file size before this control's evaluation: `WAL-CRE-SPA-A-003` (110571 bytes, IFC4X3, original source SHA256 e90e635629a85cf1942163db0f647a49edc6d24631ba72ec79a0381c9145a0de). Selection for feasibility only, no change to the 36-task roster. D_FULL source projection succeeds (200310 bytes), D_MANAGED succeeds (2574 bytes). Existing local BIBIMBAP basic_tasks.ifc projects in D_FULL, but D_MANAGED rejects millimetre units.

From original public prompt and source geometry only, developer assumes the room-facing right door edge is lower Y, interprets offset as the new wall's lower Y face, spans between the existing walls' inner faces. I0 authors a fresh native wall on original input. D0 authors a separate complete managed XML state and applies the unchanged exact-string transport and trusted compiler, not the I0 IFC. Both native outputs are hashed and frozen before grading. No private reference IFC bytes are passed to either authoring function. This is local developer code in one process, not certified blind or a production-model isolation test. No hidden-target-derived edits or repair after scoring.

| Measured independent IFC score | D_MANAGED D0 | I_NATIVE I0 |
| --- | ---: | ---: |
| Native output produced | yes | yes |
| Geometry | 0.1206496968717375 | 0.1206496968717375 |
| Semantics | 0.5 | 0.5 |
| Topology | 0.5333333333333333 | 0.5333333333333333 |
| Final | 0.38466101006835696 | 0.38466101006835696 |
| Strict pass | false | false |

Same numerical result, different actual IFC byte hashes. Unchanged negative control scores 0; reference-self positive control scores 1. Both developer outputs fail the intended geometry, semantic and topology checks. Do not tune this already scored case to hidden reference data or infer full common capability. No official scoring equivalence; evaluator is existing independent IFC-native implementation, not the original authors' executable. Source and reference SHA unchanged. Temporary outputs removed after grading, retained immutable metadata/digests only.

Report `reports/bim_edit_original_pilot_managed_native_control_20261201.json`, SHA256 `7bedbb28eeb02b83ecf6839ae608434c91efb3a9c17743655ee8028895b3be86`. Exact developer control: `tools/external_bim_edit_original_control.py` (writes report exclusively, no rerun over existing report). Source and GT stay outside Git and no provider data transfer was made.

The prior IfcEditBench acquisition is also an external path: task data revision 887e8e85108ffcf07d4febb9a7ef07a0966211f2 (1990 rows), code ea9f5dabb3be22d9a264350cabbf0b9cf6b57625, one CC BY 4.0 original Duplex IFC2X3 model (213 tasks). Author checker actually rejected unchanged original `duplex-S-fire-0331-s2` on intent; both current XML arms reject that schema. Host ifcopenshell 0.8.4.post1 differs from author's requested 0.8.5. BIBIMBAP historical actual XML-only 45 task trial remains 3/45 original-author full scores; not a paired LLM trial. No new external provider calls in this checkpoint.

Next: use original external benchmark, not another synthetic cohort. Fix only a directly blocking common capability under a new prospective external protocol; do not score-tune this pilot. Freeze exact external task set, evaluator provenance, model context/transport and provider cost cap; obtain source-specific rights/transfer approval. Report any unsupported original task in the full scheduled denominator. Official BIM-Edit paper scores remain non-interchangeable with the independent scorer.
