# G3 paper-ready evidence and experiment closure — 2026-12-02

Issue #247 / draft PR #250. Freeze the existing main experiment inventory: 144 internal factorial slots + 33 external V1 slots + 33 external V2 slots = 210 actual LLM generations. This is a count of attempts, not independent observations or a pooled accuracy estimator. No more tuning on the same external tasks. Additional paid experiments and independently sourced validation are deferred, not completed.

## Independent-source feasibility decision

Reviewed public publisher information on 2026-12-02 (metadata and abstracts only, no new IFC/answer download):
- BIM-Edit: https://arxiv.org/abs/2606.20146 and https://huggingface.co/datasets/BIM-Edit/BIM-Edit-Tasks . Original 324 tasks. The new nine-candidate audit at db75989 shows source-lineage exposure risk (7/9 share existing element GUIDs; all share spatial GUIDs; two remaining sources share six element GUIDs with each other), and one token-cap failure. No launch.
- IfcEditBench/IfcGym: https://arxiv.org/abs/2611.22307 . 1,990 edits on 13 real projects, validity/intent/dependency/preservation checkers. Potential follow-up, but no newly certified source/engine/scorer equivalence or blind roster in this project. Different environment and scoring cannot be substituted silently.
- BIBIMBAP: https://arxiv.org/abs/2611.09933 ; https://ec-3.org/publication/ec32026_271/ ; https://huggingface.co/datasets/clemenskujat/bibimbap-data . 100 CRUD tasks including 45 edits; prior local public publisher crosswalk 2026-11-19 documents exposure and per-IFC rights gaps, software MIT license not automatically clearance for source models, and mismatched multi-turn tool budgets.
- GNI BIM Dataset: https://zenodo.org/records/19722012 and https://github.com/ZijianWang-ZW/GNI-BIM-Dataset . 224 anonymized student IFC models, published CC BY 4.0 with authors' consent; publisher disclaims responsibility for embedded third-party product families. Independent tasks and sealed answers still needed. Not an edit benchmark.
- buildingSMART certification/community sample files: https://github.com/buildingSMART/Certification-datasets and https://github.com/buildingsmart-community/Community-Sample-Test-Files . Potential separately licensed source models; no comparable fixed editing task/answer protocol verified. Not all public IFC files permit derivative works.
No new provider calls or downloads. This is a scoped feasibility decision, not proof no independent external benchmarks exist. Do not replace the rejected nine with conveniently passing samples. Future independent experiment needs separate source and task/grader steward, provenance and per-asset rights review, actual source compatibility, sealed references, fixed matching and budget before launch.

## Reproducible manuscript tables

Evidence report: reports/g3_paper_evidence_synthesis_20261202.json
SHA256 e7a2303e4ec547d0ba695ef23b339c95069541af054a33dec95d146833a08275.
All values recomputed from exact pinned immutable own/V1/V2 and rejected-source screen reports. Reproduce without calls or candidate execution: python -m tools.synthesize_g3_paper_evidence --check

| Study | Arm | Confirmed pass / attempts | Unresolved | Strict success bounds (%) | Mean ITT score bounds (%) | Output tokens | Total tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| Internal | Managed XML | 46/48 | 0 | 95.83 | n/a | 17,079 | 326,295 |
| Internal | Python | 38/48 | 3 | 79.17–85.42 | n/a | 41,862 | 351,782 |
| Internal | Full XML | 29/48 | 0 | 60.42 | n/a | 77,202 | 386,218 |
| External V1 | Managed XML | 2/11 | 0 | 18.18 | 18.18 | 6,662 | 2,001,794 |
| External V1 | Python | 1/11 | 4 | 9.09–45.45 | 29.82–66.18 | 10,988 | 2,006,311 |
| External V1 | Full XML | 0/11 | 0 | 0 | 0 | 14,650 | 2,010,529 |
| External V2 | Managed XML | 2/11 | 0 | 18.18 | 18.18 | 7,776 | 2,022,752 |
| External V2 | Python | 2/11 | 0 | 18.18 | 56.47 | 11,276 | 2,026,443 |
| External V2 | Full XML | 0/11 | 0 | 0 | 4.85 | 14,286 | 2,030,009 |

ITT means intention-to-treat across all attempted slots, including zero for defined pipeline failures; unresolved values range over [0,1], not missing-at-random imputation. Internal binary native surrogate and independent external composite evaluator differ; no pooled outcome comparison. The 12 internal tasks recur across 4 conditions, not 48 independent tasks per arm. External V1/V2 reuse the same 11 tasks with nine distinct source hashes, not two independent cohorts. No inferential significance or equivalence claim. Strict external success requires all specified axes and collateral preservation, so high composite score can still fail strict success.

| Managed versus Python | Output token reduction | Total token reduction | Strict success difference bounds (percentage points) | Mean ITT difference bounds (percentage points) |
|---|---:|---:|---:|---:|
| Internal | 59.20% | 7.25% | +10.42 to +16.67 | n/a |
| V1 | 39.37% | 0.225% | −27.27 to +9.09 | −48.00 to −11.64 |
| V2 | 31.04% | 0.182% | 0.00 | −38.29 |

Paired internal (48 condition-level pairs, 12 task clusters): both pass 36, managed only 7, Python only 2, unresolved 3. V2 strict: both pass 1, managed only 1, Python only 1, both fail 8. V2 composite: Python higher 6, managed higher 1, ties 4. V2 per-operation mean score: create (n=4) managed 0 vs Python 0.2371 vs full 0; delete (n=3) 0.3333 vs 0.9222 vs 0; update (n=4) 0.25 vs 0.6243 vs 0.1334. Descriptive small subgroup counts only. All-attempt tokens include reasoning tokens in output. Both-pass-only token comparisons are secondary and subject to selection.

Pipeline V2: managed 3 admission rejects, 5 compiler rejects, 3 native scores; full 7 admission rejects, 3 compiler rejects, 1 native score; Python 2 candidate exceptions, 1 timeout, 8 native scores. Do not attribute all failures to language-model reasoning; representation coverage, compiler constraints, underlying IFC source, runtime and submission interface jointly affect pipeline. V2 changed guide, compiler and diagnostic policies and common result cap after seeing V1. V2 is a development retest rather than an independent replication or controlled effect of one intervention.

Accounting only: 210 attempts, 120 confirmed passes, 83 failures, 7 unresolved; 12,960,352 input + 201,781 output = 13,162,133 total tokens; USD 3.017052 rounded accounted estimate (includes count contingency, not invoice). Excludes earlier exploratory pilots and unlaunched 27 slots. Do not report pooled success fraction as accuracy.

## Draft manuscript narrative (English)

**Working title:** Declarative State Editing versus Imperative IFC Programming with Large Language Models: Token Efficiency and the Cost of Bounded Semantic Coverage

**Research question.** Can direct declarative document editing reduce LLM generation effort while retaining IFC edit correctness, compared with native imperative programs under matched source observations? A secondary comparison evaluates a fuller native graph representation. The managed document represents a bounded subset of BIM semantics and does not expose geometry functions or an edit command bus to the model. A trusted compiler outside the model loop infers changes from document state. The imperative arm generates executable Python/IfcOpenShell code; all arms return IFC artifacts for independent evaluation. The prototype is not a normative BIXML specification or proof of lossless native BIM representation.

**Results.** In a controlled straight-wall creation experiment, managed XML yielded 46 confirmed successes in 48 attempts, versus 38 in 48 for imperative Python (three unresolved), with 59.2% fewer output tokens. On 11 capacity-selected external editing tasks, the managed pipeline retained an output-token advantage but did not establish an accuracy advantage. Following an explicitly post-hoc development retest, both managed XML and Python achieved two strict successes, whereas mean intention-to-treat scores were 0.182 and 0.565, respectively. The managed representation used 31.0% fewer output tokens but only 0.18% fewer total tokens, because shared input observations dominated token usage. The fuller XML representation performed worse in these particular runs. These results characterize the tested representations, guidance and execution stacks, not the intrinsic capability of XML and Python in general.

**Discussion.** Compact declarative states can reduce output serialization and program synthesis burden on supported edits. The advantage does not ensure end-to-end efficiency when observations dominate the input budget, and limited semantic coverage can offset generation savings through compiler rejection. Expressivity and dependency handling are central design constraints: wider native coverage adds implementation burden; a fully explicit native graph increases generation burden. The external development retest demonstrates the limitation rather than establishing a causal improvement. A source-family held-out evaluation using independently prepared and reviewed reference tasks is needed before claiming generalization, noninferiority or superiority on arbitrary BIM edits.

**Limitations and reproducibility.** A single model/version, small synthetic task set, capacity-selected external sample, repeated source lineage, differing runtime limits/validation rules, imperfect native representation and nonofficial scorer constrain external validity. Independent-source candidate acquisition succeeded at byte identity but failed lineage screening; that cohort was not launched. All frozen results, including unresolved and rejected attempts, remain in the evidence chain. No model output is repaired or silently retried. Source IFC and raw responses remain private under existing storage policy; published results should carry source attribution and report exact protocol hashes.

## Acceptance and scope

11/11 regression tests passed: python -m unittest -q tests.test_g3_paper_evidence tests.test_reference_transport_actual_final tests.test_external_bim_edit_11_actual tests.test_external_bim_edit_v2_final. Main experimental evidence is ready for drafting, not an accepted manuscript or a completed confirmatory validation. No new worktree, main merge, product edits, or changes to prior results. The next phase is manuscript organization (method, results, limitations, references) and supervisor review; independent source validation is a separate potential extension.
