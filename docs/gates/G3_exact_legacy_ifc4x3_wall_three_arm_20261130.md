# G3 — Exact legacy IFC4X3 and original wall creation (2026-11-30)

Issue #247 / Draft PR #250. Previously exposed public case WAL-CRE-SPA-A-003. Offline developer-authored control, not a model trial. Existing single Windows checkout; no GT or new corpus. This supersedes the full-arm admission blocker documented in the previous CRUD controls gate, without rewriting its historical evidence.

## Exact schema and native precision

The installed IfcOpenShell 0.8.4.post1 maps the convenience constructor file(schema="IFC4X3") to IFC4X3_ADD2. The documented explicit version constructor file(schema_version=(4,3,0,0)) selects IFC4X3 exactly. The runtime now accepts this exact schema in the v1/v2/v3 grammar, and requires the exact reconstructed and reopened native state. No original source data is required by strict reconstruction.

The native writer rounded 481 of the 2082 original entity records' real-valued fields (e.g. 2.8000000000000003 to 2.8). Rather than relaxing the exact reopen comparison, for IFC4X3 only, the trusted writer retains the kernel's own STEP header, syntax, nonreal fields and string escaping, replacing only real lexical tokens in its generated entity records with the round-trip representation of the reconstructed typed values. Record IDs and counts and real token counts are checked; exact typed XML on native reopen remains mandatory. Neither original STEP nor agent-supplied STEP is used. Unsupported writer layouts fail closed. Existing IFC4/IFC4X3_ADD2 native writer remains unchanged. A clean legacy source-free fixture verifies high-precision coordinates, inline real/integer values and quoted numeric-looking text.

## Inherited legacy schema findings

The original source has six required-null errors: four IfcCurveBoundedPlane.InnerBoundaries and two IfcRelSpaceBoundary.RelatedBuildingElement. The latter are internal virtual boundaries; the former are exclusively owned geometry for internal physical boundaries. The existing strict compiler still rejects required nulls. Compact XML can express these exact two required-null field cases in the legacy schema; the host-only delta compiler independently validates and admits only matching inherited findings in a SHA-pinned original. It checks exact validator category and context, hashes typed forward record closure of the related boundary and the inbound usage of defective node, geometry wrapper and boundary. The original owner-history policy is retained for other observed sources. This is deliberately conservative, not a general schema waiver or a complete edit-scope oracle. New/altered or unrecognized findings are rejected; resolving defects is still subject to the existing no-new-findings rule. Negative cases cover changed defective record, changed dependent geometry, sub-writer-precision coordinate edit, unrelated required-null field, cloned defect, added usage.

No-op on the original: v1 424326 bytes, v2 189872 bytes, v3 189886 bytes, 2082 native records; exact canonical v1 equality and graph fingerprint after reopen; independent native comparator PASS (10 objects, 25 relations); source/candidate findings 6/6, introduced 0. Native schema validation is still not fully passing. Original source SHA preserved. Header metadata other than schema is not preserved.

## Three-way wall creation

Public instruction/source-only geometric bindings (existing verifier), separate explicit v3 wall and residual resources plus two path joins, independent Managed final XML, independent native Python. Stable GUIDs aligned for comparison. Wall spans approximately 4.45 m in world X, thickness 0.175 m, height 2.8 m; two requested path relations. No native output was used to author the whole-state XML. All three IFC files pass existing native parity comparator and unchanged source-relative surrogate; original roots/relationships preserved except intended containment update and new wall and two joins. Full arm exact reopened state and six inherited findings unchanged. No original room split or inferred metadata added. Room partition/full official task conditions remain unproven.

Full v3 input/final bytes 189886/191649, Managed final bytes 2798. Original whole-state final still exceeds the 32768-byte submission ceiling, and no model/token or cost measurement was performed. These are developer calibration outputs outside live trial budgets. Native and managed writers may still round existing real values; native comparator parity is not a claim of whole graph exact equality between all arms. No new official scores, paid approval, provider or frozen cohort changes.

Reproduce:
    .\.venv\Scripts\python.exe -m unittest -v tests.test_object_graph_crud_controls

Next: prospectively define and implement budget-compatible document-edit submission with complete declarative final-state validation, matched observation/accounting and no silent change to frozen candidate budget. Link common execution and source-only evaluation; rights, missing inputs, official scorer and model selection gates remain.
