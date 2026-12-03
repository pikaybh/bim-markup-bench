# G3 — Actual three-arm OWN Luna native evaluation (2026-11-30)

Issue #247 / Draft PR #250. Following the owner's instruction to proceed to the next evaluation step, evaluated the three previously collected actual model responses without further provider calls, retries, or model-output modifications. The collection report remains immutable (SHA256 f843ff5390c1f043b88c35c2d24a97decd8c943c3fb0bfc4c586cb3114f65279). The collection approval was not renewed or widened; this is a separate local evaluation, not a paid dispatch. The original 36/108 plan remains unchanged.

## Actual outcomes

One OWN synthetic task: change North Wall swept-solid Depth 3.0 to 3.3 m, preserve all other native attributes. Exact original source SHA256 10d57d3eeb6e50fb51493b03d7cb508d57eadeb76719afaeb71fa6658c3ecf58. Actual configured and returned model gpt-6-luna.

| Arm | Actual input/output tokens | Envelope bytes | Local evaluation elapsed seconds | Common exact grade |
|---|---:|---:|---:|---|
| D_FULL | 11750 / 201 | 329 | 1.172 | PASS |
| D_MANAGED | 11756 / 223 | 339 | 1.969 | PASS |
| I_NATIVE | 11769 / 472 | 1026 | 11.266 | PASS |

All three native artifacts reopened and independently graded again: IFC4X3_ADD2, exactly 138 native entities, only the target swept-solid Depth differs from source; all other typed attributes identical. The three output typed graphs are exactly equal. Additional independent native object/relationship/geometry comparator passed both XML-vs-Python pairs (8 native objects, 10 relationships, 1e-6 m/m3 tolerances, zero mismatched categories). Source hash unchanged; no matching OWN containers remain. Output byte SHA256:
- D_FULL f4c4703bfbc416d409e696806963ad88bba361768ce91df0d5aa947e2e5edc1f
- D_MANAGED c30fee1b2900ab0c8c3f17d846850acd189a717c1558689290cdb1e1fa4b5cdd
- I_NATIVE 0846754c5cc8b5b7c86c7b1bf0d33b4b5d48b7055dda5346e5c58106711c6cd9

Output tokens include reasoning. For this one successfully completed task, D_FULL and D_MANAGED consumed respectively 57.4% and 52.8% fewer output tokens than I_NATIVE; total input-plus-output tokens differ much less because the full shared observations dominate. Local elapsed times are descriptive only: XML uses trusted Windows compilation and Python uses the Linux Docker worker, admission/cleanup and additional independent grading. Not matched runtime performance, not a statistically supported general advantage.

## Execution and custody

New tools/evaluate_own_luna_actual.py reads the fixed collection DB in read-only mode, rechecks pinned collection report, original request/response/count hashes, usage receipts, submitted envelopes and reconstructed final documents. Uses a fresh exclusive evaluation directory under the existing private run directory, one claim per arm, no overwrite or automatic rerun. The two XML arms use the existing common compiler and evaluator. The actual Python code was manually reviewed before execution: only IfcOpenShell import, expected OWN source/output paths, wall GUID/name/representation and prior-depth checks, one depth edit. Admission restricted to exact reconstructed script SHA256 a900668c082cc8ec3c3ff461ec443987ec4e976c743bc7494c8194b76607c66e; no general generated-code approval or AST-only sandbox. The existing pinned OWN Docker worker executed it without host import/exec, removed the candidate container before separate native/OS-isolated grading, then common exact evaluation passed. No credentials or external corpus mounted. This narrow post-collection admission and runtime mismatch are disclosed limitations.

Actual CLI exit 0, final summary SHA256 fcdcff0abab69cb222819bd5d2005e8db31392b0fa3770c3c4827586714f6069. The exact summary is preserved in reports/g3_own_pilot_luna_actual_evaluation_20261130.json. Raw candidate text, actual native IFC outputs and claims remain local/private. Two negative custody tests (wrong collection report pin and wrong reviewed script pin) correctly rejected before execution. Python compilation check passed. The independent rechecks did not rerun candidate code. No more paid inference or repeated evaluation required.

## Next priorities

The one-task OWN pilot now has actual 3/3 native success; not the original BIM-Edit benchmark. Before larger trials, prospectively specify a representative unseen OWN task cohort, generalizable and independently reviewed Python isolation admission, matched information/budget controls, and per-task independent exact evaluation. Separately address official source rights, scorer access and frozen original 36/108 feasibility. Do not enlarge paid scope under this consumed three-call approval. No official tasks scored.
