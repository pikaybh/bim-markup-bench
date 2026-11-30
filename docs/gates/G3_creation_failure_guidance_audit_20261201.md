# G3 — Actual creation failure audit and prospective guidance clarification (2026-12-01 KST)

Issue #247 / Draft PR #250. Follow-up to cdd3d3d. No provider calls or additional API spend. Original collected responses, evaluation, score denominator, schema, compiler, oracle and historical requests are unchanged.

## Frozen-contract root-cause audit

Read-only reconstruction from the actual collection ledger, after verifying the pinned collection report and all nine request/source/receipt identities via tools/evaluate_own_crud_luna_actual.inputs. Inspected the actual language.md, common/treatment guidance and the existing runtime. Both rejected create responses had correct intended wall dimensions and location, but failed different declaration constraints:

- D_FULL: the new Wall declared localOrigin; the uniquely owned Cartesian point reached through its placement also declared the identical Coordinates. The new extrusion correctly omitted native Depth while declaring extrusionDepth at object level. src/runtime/standalone_object_graph.py expand_object_graph checks that the native attribute is absent when supplied as a lifted field and rejects Duplicate native/lifted value. The actual prompt mentions native-unit/local-frame lifted fields, and examples in the original source implicitly omit the lifted resource attributes, but does not explicitly require exclusive declaration of the value or explain lift eligibility. The full graph also has a different root/identity model from the shared managed language reference. This is a documentation gap, not evidence that the parser incorrectly rejected valid v3.
- D_MANAGED: new wall included an invented ifcGuid, despite the actual runtime's deterministic allocation. The supplied v0.1 managed reference says ifcGuid is optional on a newly declared object and that new objects receive derived/computed GUIDs before export; it does not explicitly forbid supplying a new object's GUID. binder.py rejects *any* supplied GUID on a new local id, existing ones must retain the exact source GUID. This is a real wording/runtime mismatch. The model's submitted GUID was not accepted; it must be omitted. D_FULL and D_MANAGED identity policies differ.

Neither finding establishes a causal effect on LLM success without a prospective experiment.

## Diagnostic counterfactual (not a scored trial)

On temporary copies, removed only the offending native point Coordinates attribute for D_FULL and only the new wall ifcGuid for D_MANAGED. Reconstructed a separate literal edit envelope, ran the same compiler and unchanged independent source-relative evaluator. Both diagnostic variants PASS, 69 native records and all untouched records exact; no other geometry/identity changes to the submitted markup. The duplicate-value rule and GUID allocation rule alone were sufficient to explain these two observed failures for the fixed source. No relaxed validation, automatic repair or retry of the original trial. Diagnostic IFCs were temporary and were not published as experiment outputs.

| Arm | Original reconstructed final SHA256 | Diagnostic XML SHA256 (before canonical formatting) |
|---|---|---|
| D_FULL | 0f632dcea21066e48012830acb76cf355b57304f2bb813868b4488a6982d72fa | be49253dd3c16ddbda21316589d2c5bbba1de65ecb4e73794fd369b8d581f0bb |
| D_MANAGED | 967809f1971ec7cd8e431baeeb8dd8c732a5e6c81537565caf30a0ce03b8d5d0 | 12f4397b562bf39083dc8d1b15bb05b9b53c325992cd99d0d2baded73aa6e4bf |

Historical ITT result remains D_FULL 2/3, D_MANAGED 2/3, I_NATIVE 3/3 (7/9). The two diagnostic PASS results are developer-intervened counterfactuals, not model successes, and must not enter any score or token-efficiency denominator.

## Prospective versioned documentation intervention

spec/creation_identity_clarification_v1.md SHA256 897651b58bc968b6be3e752d9e6a2e6a0235b2a6dfc984dd8726087e6b8efc9d. Clarifies representation-specific identity, native/lifted single-authority, eligible binding and resource/relationship rules. Does not include actual response text, source-specific dimensions/IDs, expected output, extra tools, examples of the failed task or an automatic fix. I_NATIVE keeps its existing native authoring guidance and sees the same common note as both XML arms. src/runner/creation_guidance_candidate.py creates a distinct prospective request by appending the identical note to the shared catalog and source text, updates five to six files and gives the note precedence over ambiguous earlier wording. All other request settings and treatment remain identical. Existing request function not altered; no live dispatcher for new variant.

New distinct development-only Courtyard fixture OWN-GUIDANCE-C-CAL-001, source SHA256 4ac07d700f91cc104046ef59f09aca1f5d69e7249fb739347166ad1c81905c49. New geometry/dimensions/GUID family; not a certified unseen, representative or preregistered cohort. Two correct developer XML creations passed the unchanged native grading core. Three negative variants (duplicate localOrigin/Coordinates, duplicate extrusionDepth/Depth, explicit new managed GUID) rejected, no published result. Tests also verify identical shared note for every arm, unchanged other request fields/source/target/treatment and unmodified baseline requests. The initial test aliasing bug in the shared-packet comparison was fixed by deep-copying expected snapshots (no runtime change).

Local reference counts on SYSTEM + newline + serialized input:

| Arm | cl100k baseline → clarified | o200k baseline → clarified |
|---|---:|---:|
| D_FULL | 6575 → 7241 | 6517 → 7177 |
| D_MANAGED | 6577 → 7243 | 6519 → 7179 |
| I_NATIVE | 6593 → 7259 | 6534 → 7194 |

All arms receive +666 cl100k / +660 o200k tokens; below 20k input cap, not provider counts. Added explanation has a nonzero input cost; future comparison should include all input/output tokens. No conclusion about improved LLM success until actual prospective evaluation.

19/19 targeted tests PASS (24.005s), including three new guidance/contract tests and existing nine-slot ledger, worker and protocol tests. Existing nine request pins verified via Inputs.verify. Prior collection report SHA256 7d449c6e80999d02fe60bbeab330a6eef7d2a003d3857664735f3ea3ea1879bc and evaluation report SHA256 b4cebac6a35613d5c6ab4e59e3904bfc6543588356f622b833dbb237fda8a6eb verified unchanged. Original 36/108 candidate and official rights/scorer gates unchanged.

## Next

Freeze a new, distinct prospective creation-focused cohort and baseline/clarification paired design before collecting any more LLM responses. Include additional geometry/object types only where all arms have independently verified coverage, matched observation access, equivalent evaluation and explicit failure taxonomy. Measure added input cost as well as accuracy, include every attempt, balance order where feasible, and obtain new budget approval before calls. Do not retest the two failed old responses as evidence of improved model performance.
