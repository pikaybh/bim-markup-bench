# G3 — Post-hoc failure audit and prospective literal-edit candidate (2026-12-01 KST)

Issue #247 / Draft PR #250. The actual 36-slot trial remains frozen at 20 PASS, 16 FAIL, 0 unresolved. This audit is descriptive, not a new experiment or repaired score.

## Verified original failures

The read-only audit reconstructs all source/request/receipt bindings through the existing actual-collection verifier and independently matches the pinned collection and evaluation reports. It inspects literal spans and final document structure without repair, compiler execution, generated Python execution or provider calls.

| Observed evidence | Affected rejected slots |
|---|---:|
| Any original-line position/boundary error | 10 |
| Insert after section close | 7 |
| Existing record replaced at the wrong original coordinate | 4 |
| Duplicate section close at replacement boundary | 1 |
| Local-origin native/lifted attributes both declared | 3 |
| Legacy Levels section authored | 2 |
| JSON syntax | 1 |
| File identity copy error | 1 |
| Python import policy | 1 |

Categories overlap. The three local-origin findings include a case masked by an earlier structural rejection. They include both equal and unequal values; no rule to silently pick one. Two first-stage duplicate-ID rejections are wrong-span replacements of an existing relationship, not necessarily incorrect new-ID allocation. In the Gallery baseline full-graph response, the containment relation at original index 35 is replaced at 36, retaining the original relation and overwriting an unrelated point. New resources are inserted at 58, after the closing Resources tag at 57. These are observed interface-level violations, not proof that a different interface would produce successful geometry.

All 36 actual prompts contained the legacy toy Building language reference describing ordered Levels, Elements, optional Relations. The editable ManagedState grammar requires exactly Elements, Relations; levels are resolved against the immutable source. Two rejected managed responses actually authored Levels. The common clarification of identity rules did not explicitly correct this root/section mismatch. The original Python reference does not list the complete allowed-import roots. One actual rejection used os; another submitted a 63-character instead of 64-character base hash. Retain those failures and the Python policy.

Audit report: reports/g3_creation_guidance_failure_audit_20261201.json
SHA256 880105a2455b41fe783f4c3162f3ff393470742a761f83f18b084e8dbf67df65.
No raw response text or generated Python committed.

## Prospective intervention A: exact-text replacement

tools/exact_text_replacement_candidate.py implements a generic, offline literal text transport. It accepts the same file identity envelope and a list of old/new string pairs. Each old string must occur exactly once in the original immutable document; replacements resolve against the same original bytes, not intermediate edits. An insertion uses a retained surrounding literal anchor in its replacement. Empty old text is allowed only for a single edit against an empty target. Overlapping, ambiguous, missing, unchanged, stale and out-of-budget edits fail closed. All three representations can use the same transport, including authoring an empty Python file. No XML parsing, geometry, semantic mutation command, fuzzy matching, repair, implicit ID allocation or schema changes occur in the transport. The resulting literal document still needs the unchanged representation-specific validation and compiler.

The developer-control helper produces literal edits from known trusted control documents, never from answers for a model. Six sources x three arms yielded byte-identical final documents to the historical line-edit controls (18/18); 12 XML results were admitted by the unchanged validator. Python bytes were compared only, not executed. This is engineering parity, not evidence of a higher LLM pass rate. The implementation is not wired into the live collection path.

## Prospective intervention B: version-correct documentation

Before a new experiment, supply current, version-specific reference texts for every arm rather than the conflicting legacy toy grammar. Keep the same references visible to all arms. Explicitly distinguish:
- Full graph: IfcGraph / Objects / Resources; existing ID retention, unique new IDs and valid references. Preserve full graph and the authoritative lifted-field rules, including omission of the corresponding native attribute.
- Managed state: ManagedState / Elements / Relations, immutable source level references; do not create Levels or invent ifcGuid for new elements. Scope remains source-backed; no new supported operation implied.
- Python: solution.py, /input/input.ifc, /output/result.ifc, allowed import roots ifcopenshell, math, numpy; no os or other unauthorized imports. Do not weaken the worker policy.

Do not silently change the old reference or frozen requests. Prepare separate prospective prompt construction with explicit precedence, inspect exact generated prompts, and test positive and negative fixtures. To attribute effects, compare the old/new transport under a fixed reference condition and old/current references under a fixed transport (or a factorial design). Use new, prospectively frozen source families and same model/budgets across arms. An additional host-bound identity/structured-output intervention is separate, since it changes submission requirements; this candidate retains the echoed filename and SHA256. No new live approval, budget, external dataset or official scoring. The historical 36-slot result remains unchanged.

## Verification

    .\.venv\Scripts\python.exe -u -m tools.audit_creation_guidance_failures
    .\.venv\Scripts\python.exe -u -m unittest -v tests.test_exact_text_replacement_candidate tests.test_creation_guidance_actual_analysis

Actual audit exit 0, all 16 failures inspected, 10 position-evidence slots. 11/11 unit/regression tests passed (1.722 s). One IfcOpenShell dependency deprecation warning (datetime.utcnow) during fixture generation, not a failure. Historical collection/evaluation hashes verified. No live API calls or evaluation reruns. Next implement and freeze the corrected reference/transport comparison separately; neither developer-control parity nor this post-hoc audit licenses rescore or predicts model success.
