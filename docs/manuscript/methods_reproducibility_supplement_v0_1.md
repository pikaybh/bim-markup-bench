# Methodological and reproducibility supplement — v0.1

2026-12-05; issue #253; base 03539db5b1abb3a9a18d9889442bca2e11a0bdb1.
Documentation of completed developmental studies, not a prospective
preregistration, official benchmark reproduction or new execution approval.
Read together with the manuscript draft and exploratory disclosure supplement.

## S1. Experimental contrasts and units

| Setting | Internal factorial | External V1 | External V2 |
|---|---|---|---|
| Unit | 12 synthetic straight-wall creation tasks, repeated in 12 conditions | 11 capacity-selected BIM-Edit tasks | Same 11 development tasks |
| Representations | D_MANAGED, D_FULL, I_NATIVE | Same three | Same three |
| Reference bundle | legacy/current | current | updated API guidance and compiler policies after V1 |
| Literal transport | line/exact | exact | exact |
| Slots | 144 (48 per arm) | 33 (11 per arm) | 33 (11 per arm) |
| Model recorded | gpt-6-luna | gpt-6-luna | gpt-6-luna |
| Reasoning effort | low | low | low |
| Input screen/cap | 20,000 tokens | 260,000 tokens | 260,000 tokens |
| Output cap | 6,000 tokens | 6,000 tokens | 6,000 tokens |
| Model submission | one; no tool loop, repair, feedback or retry | same | same |
| Evaluation | source-relative native binary surrogate | independent IFC triple comparison | same independent scorer |
| Execution policy | host XML / isolated Python | asymmetric export constraints | host XML 180 s deadline check / isolated Python 15 s wall limit; 262,144-byte IFC cap for all arms |

Internal Williams 12-cell order balances each condition once at each
within-task position and every directed adjacency once across tasks. This
does not guarantee control of global provider drift; no sampling seed or
deterministic model output is claimed. Legacy/current documentation differs
in content and length, not just wording. Legacy/line is not the earlier
Baseline/Clarified trial: common one-shot contract and identity guidance
changed. V2 jointly changed several components after reviewing V1; it is
a development retest, not a one-factor intervention or independent replicate.

The external 36-task roster yielded 11 tasks in the main cohort, one separate
smoke, 18 capacity blocks and six missing pairs. Nine distinct source byte
hashes are not nine independently certified building lineages. Unsupported
and missing roster members remain disclosed; the 11-task ITT does not
estimate all 324 BIM-Edit tasks. A later 9-task candidate was screened but
not launched (lineage and capacity gate). Do not impute its 27 slots as
actual outcomes.

## S2. Information boundary and authoring surface

Common observations include native IFC STEP and both XML representations,
task instruction and reference bundle. Shared observation digests are matched
within each comparison condition; editable bases and arm-specific contracts
differ. Source-only metadata masking in the external protocol excludes
private grading annotations and references. Equal shared information does
not imply equal prompt length, model action affordances or computational
resources.

- D_MANAGED edits a complete managed document state tied to immutable
  backing IFC; stable identity differences yield creates, updates and deletes.
  Unmanaged resources are outside the authoritative editable subset.
- D_FULL edits explicit native entity, resource and relationship graph state;
  graph reconstruction/validation is outside the model loop.
- I_NATIVE edits an executable Python program (empty editable base for V2)
  which is reviewed and run against read-only input inside the pinned worker.

Generic text edits are bound to file identity and base digest. Line transport
addresses original text lines. Exact transport replaces unique, nonoverlapping
literal anchors in the original base, not semantic BIM operations. The
accepted final bytes are not repaired. XML does not expose BIM authoring
functions to the model; the trusted compiler has its own capability limits.
Python is subject to an AST/import/path policy and resource bounds. Both
are implemented pipelines, not pure comparisons of language syntax.

V2 worker image:
sha256:2ce0d57dff6ea443c7f5ffffd29cf8b1b50a141b77574aae5ca4646f45f3a1ee.
XML deadline checking is not an interruptible OS sandbox equivalent to
the native worker. Do not treat runtime limits, host/worker CPU time or
native grade rates conditional on admitted output as matched end-to-end
resource measurements.

## S3. Evaluation definitions from implemented code

### S3.1 Internal binary surrogate

Source: src/runner/own_crud_native_core.py; see pinned oracle in the
factorial manifest and isolated-control gate. The scorer requires
IFC4X3_ADD2, valid source digest and regular source/result files bounded
to 256 KiB. Output schema validation uses express_rules=False. For
CREATE_WALL it requires one new root of class IfcWall with a new GlobalId,
unchanged existing STEP records except the expected containment addition,
no unrelated new resources, one representation with expected extrusion
depth, and original containment identity. Certain IFC SET attributes
are normalized. The geometry must match the prescribed world box corners,
volume and 12 triangular faces at tolerance 1e-6. The surrogate is binary,
strict and intentionally narrow: equivalent native representations with
different STEP identities or triangulation can be rejected. This is not
a general IFC semantic-equivalence test and differs from the external
metric. The isolated grade and host cross-check agreed for completed
internal native grades in the frozen report.

### S3.2 External three-axis score (independent-reimplementation)

Implementation: src/evaluation/bim_edit_scorer.py,
geometry_metrics.py, semantic_diff.py and topology_metrics.py in the same
directory. Version independent-ifc-three-axis-v0.1; strict threshold 0.98.
This is not the original author executable. The scorer accepts native
IFC4X3 project models; source/reference invalidity, unsupported target,
or incompatible length-unit convention is reported as blocked rather
than a measured native score. Invalid predicted IFC receives zero axes.

Target association: create expects exactly one newly added reference
product of specified class; prediction matches that new GlobalId if
present, otherwise nearest new scorable product by world-AABB center
(distance ties within 1e-6 are ambiguous). Update/delete use the single
grader-only original target GlobalId. Wrong class is penalized in
semantics; nearest geometry is not a proof of semantic correspondence.

Geometry G: sample 384 points per target from native world-coordinate
triangle meshes, area-proportional triangle selection and uniform
barycentric sampling, RNG seed 2607 per sampling call. Let d be the
median of the concatenated two directed nearest-neighbor Euclidean
distance arrays and L the joint sampled bounding-box diagonal.
G = exp(-5*d/L). If both maximum full-mesh AABB-coordinate difference
and median distance are <= 1e-6 m, G is set to 1. Missing prediction or
unsupported predicted mesh yields zero with failure code. Delete uses
1 for absence of source target identity and 0 otherwise, not mesh
sampling. Different valid tessellations can yield nonidentical finite
samples; median distance can miss localized errors.

Semantics S: 0.5*(exact IFC class match + fraction of reference
properties matched). Reference keys include Name/ObjectType/PredefinedType,
non-inherited property sets and direct material type/name where available;
id, Tag, LongName and Description are excluded from property payloads.
Numeric comparison uses relative tolerance 0.05 and absolute tolerance
1e-6; booleans exact, other types exact. Empty reference property set
has fraction 1; unmatched predicted extra target properties are not
directly penalized by this fraction. Delete semantic score is the
same identity-absence indicator. Any unexpected collateral mutation
halves the semantic score and precludes strict pass.

Topology T: compare added/removed node and directed relationship edge
sets relative to the same source. Nodes are scorable product GlobalId/class
pairs. Edges cover spatial containment, aggregation, voiding, filling,
space boundaries (physical/virtual and internal/external metadata) and
element connections. Alias newly matched create-target GUID to the
reference GUID. F1(A,B)=2*|A intersection B|/(|A|+|B|), with both empty
set score 1, one empty set score 0. T=0.3*node_F1+0.7*edge_F1, except
when no reference node or edge edits are expected: score 1 only if
neither is predicted, otherwise 0.

Collateral: for scorable non-target products compare class, selected
properties/material, rounded placement matrix, world mesh bounds and
triangle count against reference if intentionally changed, otherwise
against unchanged source. It covers the seven supported classes
(IfcWall, IfcSlab, IfcSpace, IfcDoor, IfcWindow, IfcColumn,
IfcOpeningElement) rather than every IFC entity or invariant. It does
not prove complete mesh equivalence, code compliance or losslessness.

Composite C=(G+S+T)/3. Strict pass requires each axis >=0.98, clean
collateral audit and no failure codes. Source, reference and result byte
digests are checked before and after scoring. Evaluator consumes IFCs,
not model responses; grader-only targets and references stay outside
the LLM/worker interface. This single-reference metric may penalize
alternative legitimate edits. No change to scorer or existing scores is
proposed in this supplement.

## S4. Analysis, failure attribution and cost

For n scheduled slots, p confirmed strict passes and u unresolved,
strict identification bounds are [p/n,(p+u)/n]. For composite scores with
known sum c, bounds are [c/n,(c+u)/n], counting defined pipeline failures
as zero, not as a native grade. Bounds are not confidence intervals.
Paired difference bounds use opposite endpoints. Repeated task/condition
pairs and reused external sources are not independent trials; there
is no confirmatory significance, equivalence or noninferiority inference.

Keep submission admission, trusted compilation, native execution,
independent score and unresolved infrastructure separate. V1 four
native unknowns remain unresolved; internal three unknowns remain
unresolved. V2 confirmed candidate traceback and wall-limit failure
are pipeline failures under the frozen V2 classification. V2 diagnostics
cannot retroactively classify V1 or prove a particular model reasoning
failure. All-attempt output and total token reduction = 1 minus
managed/Python token ratio for the relevant token category.
Reasoning tokens are included in output, not added again. Count requests
are separate from generations. Usage-based generation estimate and
conservative count contingency are not provider invoices or confirmed
account-level charges.

## S5. Evidence and offline reproduction

Historical package pin in pyproject.toml: Python >=3.12,<3.13,
IfcOpenShell 0.8.4.post1, OpenAI SDK 2.48.0. Current Windows venv
observed on 2026-12-05: Python 3.12.2 AMD64, IfcOpenShell 0.8.4.post1,
NumPy 2.5.4, OpenAI SDK 2.48.0. These current observations are not proof
of the historical host OS/package state; worker digest is separately pinned.

| Evidence | SHA-256 |
|---|---|
| configs/own_g3_reference_transport_factorial_v1.json | ad484d3b872fe3a1ff77696fb9356a1f1b5caffac357ca805c9433d8daad368f |
| manifests/external_bim_edit_development_v2.json | 71d371e14789f35991a929ba43645536b957fd50849bd23258c800c5a598029e |
| reports/g3_reference_transport_actual_collection_20261201.json | c9c02a06ab870c6108e63ffa719accdd3e7500c4cf2038511181db2a60a205b3 |
| reports/g3_reference_transport_actual_evaluation_20261201.json | 67b10f5042e938738eb0b0db13b72a4dd52d3f492db0d73be6e894fa394b85e5 |
| reports/g3_reference_transport_actual_paired_analysis_20261201.json | 786b1fa0de2b081a18fe6f1700ffabd4307c5d08b94be07c418a77d9b48f5e6a |
| reports/external_bim_edit_11_task_actual_20261201.json | e25cf0d03cc3a531d062f3fab2c4516390214d31b3aea7dd7977040137c5dab9 |
| reports/external_bim_edit_v2_actual_collection.json | f99f2547379400282b5705f47e095f475df83b803c70953b3424957fce2a24aa |
| reports/external_bim_edit_v2_actual_xml_evaluation.json | 84c796e7b1b271be58c5308e2ec6730e63f5752c1ac8ed04456ced654a6fdc86 |
| reports/external_bim_edit_v2_actual_native_evaluation.json | a9cf1e2c0a53a0be96b8b437dd1b53f3b610aa187e4ecbcb5a44e1244d1073d8 |
| reports/external_bim_edit_v2_actual_comparison.json | 9f8a961e5f92e7ed089c680ee58e010b2aa16b040bba5830d6266e1dd0342976 |
| reports/g3_paper_evidence_synthesis_20261202.json | e7a2303e4ec547d0ba695ef23b339c95069541af054a33dec95d146833a08275 |

From repository root with the pinned Python environment:

```powershell
python -m tools.analyze_reference_transport_actual --check
python -m tools.analyze_external_bim_edit_11_actual --check
python -m tools.synthesize_g3_paper_evidence --check
python -m tools.render_g3_manuscript_tables --check
python -m unittest -q tests.test_g3_paper_evidence tests.test_reference_transport_actual_final tests.test_external_bim_edit_11_actual tests.test_external_bim_edit_v2_final
```

These commands reconstruct descriptive analysis from frozen committed
reports, not candidate IFCs or model inference. The document table above
can also be checked offline: read each listed path in binary mode and
compare hashlib.sha256(bytes).hexdigest() with its listed digest.
Prospective manifest status fields deliberately remain offline/not approved;
actual execution permissions and receipts are separate historical evidence,
not reusable authorization.

Primary protocol and execution references: docs/gates/
G3_reference_transport_factorial_20261201.md,
G3_reference_transport_isolated_controls_20261201.md,
G3_reference_transport_actual_final_20261201.md,
G3_external_bim_edit_11_actual_20261201.md,
G3_external_bim_edit_v2_actual_collection.md,
G3_external_bim_edit_v2_final_comparison.md and
G3_paper_evidence_closure_20261202.md.

Raw provider receipts, requests, candidate source/IFCs, original IFCs and
references remain private; report-based reproduction is not a full public
end-to-end reproduction package. A qualified independent reviewer needs
licensed data access, exact runtime artifacts, private custody verification
and an independently frozen cohort. No new launch, release, scoring
change or claims of independent confirmation are authorized here.
