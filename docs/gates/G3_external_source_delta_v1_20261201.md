# Prospective P0 external source-defect delta compiler v1 — 2026-12-01

Issue #247 / draft PR #250. Based on the frozen external BIM-Edit failure diagnostics, not a rerun of the 33-slot experiment. No model/provider calls, task target data, candidate repair, or score changes.

## Policy

A new host-selected source-bound compiler `src/runtime/external_source_delta.py::compile_external_object_graph` accepts the same complete object-graph XML as the strict compiler. The source is selected by the host and SHA256-verified; it is used for defect auditing only, never as a supplier of omitted entity state. No XML command language, silent source normalization, or blanket error waiver. Existing strict import and historical trial paths remain unchanged. The native writer adds a narrowly opt-in exact-real serialization path for IFC4/IFC4X3_ADD2 in addition to the existing IFC4X3 path; all previous callers retain the default.

Supported inherited findings are:
- wrong typed reference in IfcOwnerHistory.LastModifyingApplication: bind entity record, offending reference target forward closure, direct inbound reference usage (record identity/type/field/aggregate path) of owner and target;
- empty IfcRelAssociatesClassification.RelatedObjects: bind complete forward closure and inbound usage of defective relation;
- existing narrow legacy IFC4X3 boundary policy (required-null plane, existing narrowly supported virtual boundary finding): reuse exact boundary closure and incoming context verification.

Compare complete finding keys and multiplicity, not error totals. Reject any new, modified or unrecognized finding, incorrect source hash, invalid graph, duplicate GUID, lost native state or mismatch on reopening. A finding may disappear through an explicitly authored edit; the compiler never repairs it automatically. This is not a full model dependency/scope oracle: conservative context checks can refuse legitimate changes, and direct inbound usage does not certify all transitive semantic effects. Header byte identity and full semantic preservation are not claimed. Validation is IfcOpenShell native schema validation with express_rules=False, not all IFC EXPRESS rules.

## Measured controls

Before: original strict whole-graph round-trip 0/9. After: all nine exact original source hashes (seven IFC4X3_ADD2, two IFC4X3) reconstructed with exact canonical entity state and all 34 original findings unchanged. All nine also accept one independent Cartesian point insertion with exact binary64 coordinates; every existing record verified unchanged. The independent point is deliberately not a benchmark task answer. One real source wall name change verified exactly one changed record. No new findings. These are engineering controls, not LLM outputs or external task accuracy measurements.

Original source screen SHA 25b082663a227ecb8db683065ddb989e9766a2407643bf0e5e4222b0386f8bfc; original strict round-trip report SHA 43bcb5560ec9ba6c61d1d800d7cf0e0e52c875c19a9dcaf6099efd7767204d68. New source-only control report `reports/external_source_delta_v1_controls_20261201.json`, SHA256 89546c1648c7b6328139f40c29e4e20add9565261f3480bf83ae1d47a3a55685. The initial uncommitted summary erroneously counted zero successes because dict expansion overwrote the PASS label. Corrected the labels and derived totals directly from the hash-verified nine-by-two successful records (initial SHA 34013a91d5fa2deaf90fc632273f71691d6d58750b8746fd5f4ac859b3a6d870); no control rerun or historical outcome change.

Tests: 8 new tests (including two classification negatives in one test, owner mutation and new usage, boundary geometry mutation, wrong source hash, new unknown defect, exact existing wall edit, pinned report verification). Existing source-delta and actual 11-task report regressions: 6/6. All passed. Reproduce offline: `python -m unittest -q tests.test_external_source_delta tests.test_standalone_source_delta tests.test_external_bim_edit_11_actual`. Source-only control script writes a new report exclusively and refuses overwrite; the existing report is verified without rerunning it.

P0 source-only capability gate passes for these nine sources. Not enabled in a new live authoring protocol yet. Next: managed XML support for independent door and space CRUD/topology (P1), then Python installed API reference and diagnostics (P2/P3). Any future paid protocol requires its own frozen scope, fair validation contract and authorization. No product changes, no new worktree, no main merge.
