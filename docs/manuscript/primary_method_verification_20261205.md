# Primary-method verification addendum — 2026-12-05

Issue #257. Updates the access-status entries, not the frozen data, of
related_work_crosswalk_v0_1.md. Targeted follow-up, not an exhaustive
literature review. No benchmark payload, target GUID, answer artifact
or reference model obtained.

| Study and inspected source | Agent interface and budget | Evaluation and comparability |
|---|---|---|
| BIM-Edit v3, [primary HTML](https://arxiv.org/html/2606.20146v3), sections 3.1–3.2, 4.1 (Exa retrieved article; direct HTML/PDF failed) | Iterative Python execution, maximum 20 tool calls per task | Manually authored target IFC, edit-graph geometry/semantics/topology. 324 tasks; seven models. Our 11-task one-shot subset and independent evaluator are not official reproduction. |
| BIBIMBAP, [article body](https://arxiv.org/abs/2611.09933), Evaluation Metrics, Experiments, Code-Execution Pipeline | Python with preloaded IFC and explicit commit, maximum 25 calls. Three repeats for three models, one for others | Task-specific existence, location, dimensions, integrity or retrieval checks; 100 CRUD tasks. Our earlier 45-edit projected cohort and 36 actual attempts excluded retrieval and had no paired native arm. |
| IfcGym/IfcEditBench, [article body](https://arxiv.org/abs/2611.22307), sections 3.2–3.3 and Appendix A | Transactional CodeAct snapshots, helper package, maximum 20 tool rounds; SFT then GRPO with verifier rewards | Conjunction of relative validity, intent, dependency and preservation; alternative satisfying edits need not match target file. 1,990 edits on 13 author-described held-out projects. Our one-shot comparison does not match this agent or trained model. |
| KIR v1, [primary abstract](https://arxiv.org/abs/2609.14578), indexed author abstract | Typed repository program lowered to Revit, operation contracts and witness/refusal evidence | Character compression versus emitted C# and offline stress/verification results. Abstract explicitly states direct-host-code agent comparison is specified but unexecuted. Supports narrower empirical motivation, not priority or cross-host performance claim. Primary full text still unavailable. |

BIM-Edit v3 adds Ashwin Nedungadi to the author list relative to the
older indexed abstract. Inspected version: Bharathi Kannan Nithyanantham,
Clemens Kujat, Tobias Sesterhenn, Stefan Telgmann, Ashwin Nedungadi,
Jörn Plönnigs, Christian Bartelt, Stefan Lüdtke, arXiv:2606.20146v3.
The historical dataset manifest remains authoritative; the cited paper
revision does not silently change our historical dataset revision.

## BIM-Edit metric operational differences

| Axis | Published v3 section 3.2 | Frozen independent evaluator |
|---|---|---|
| Edit set | Changes across edit graph, including modified geometry, attributes, classes and relations | One grader target for geometry/semantics; scoped topology and collateral audit |
| Geometry | Surface samples pooled over edited objects; median bidirectional Chamfer normalized by joint diagonal; alpha=5 | Target-only 384 points per mesh, seed 2607, same general decay; extra AABB/exact tolerance rule, delete identity absence |
| Target association | Hungarian matching by oriented bounding-box IoU when identities differ for semantic scoring | Source GlobalId for update/delete; new target ID or nearest world-AABB center for create, ties rejected |
| Semantics | Mean class and task-relevant property scores over edited reference objects | Class and selected non-inherited properties/material/name for one target, collateral penalty |
| Topology | Greedy bipartite alignment of edited nodes; node/edge F1 weighted 0.3/0.7 | Scoped identity/class deltas and six relation families; alias matched create target, no general graph alignment |
| Composite | Unweighted three-axis mean | Same aggregation; extra strict threshold 0.98 each axis, clean collateral, no failure codes |

Based on source and implementation inspection, not official evaluator
execution. Shared equations do not imply score equivalence. Original
benchmark results cannot be ranked against our 11-task all-attempt scores.

BIBIMBAP task-specific integrity checks and IfcGym intent, dependency
and preservation checks motivate a separate future specification-based
evaluation on independent sources. No reuse of hidden answers/checker
code. IfcGym validity itself is bounded (relative schema findings, touched
geometry and decomposition cycles), not regulatory conformance.
IfcGym Appendix A lists public project families including city_house_munich,
digital_hub, duplex, dental_clinic, schependomlaan and molio. Check these
against new source provenance and our prior source fingerprints; the
1,990 tasks are clustered, not independent buildings.

## Manuscript disposition

Retain v0.2 as prior snapshot. Integrate exact tool budgets, explicit
scorer deviations, corrected BIM-Edit v3 reference and KIR's stated
unexecuted comparison. KIR full text, Wang et al. direct IFC rewriting
primary method and several other publisher-only articles still require
verification. HTML/PDF retries failed for inaccessible sources. No
systematic coverage or new publication priority claimed.
