# Declarative State Editing versus Imperative IFC Programming with Large Language Models: Token Efficiency and the Limits of Semantic Coverage

Manuscript draft v0.3 — 5 December 2026. Supervisor review; title, authorship, affiliations and venue provisional. Frozen main evidence snapshot c7cff173d2a61d2e967027407d0f2f56bb967c23; results and scoring unchanged.

## Abstract

Large language models (LLMs) can edit building information models by generating executable programs, but an alternative is to modify a declarative description of the desired model state. We compare managed XML backed by an immutable Industry Foundation Classes (IFC) source, fuller native-graph XML, and imperative Python/IfcOpenShell programs. Within each condition, the three arms receive matched source observations, and resulting IFC artifacts are evaluated outside the model loop. A developmental factorial experiment comprises 144 generation attempts over 12 synthetic wall-creation tasks. Two subsequent experiments comprise 33 attempts each on the same 11 capacity-selected BIM-Edit tasks, the second being a post-hoc developmental retest. Managed XML achieved 46/48 strict successes internally, compared with 38/48 confirmed successes for Python (three unresolved), while reducing output tokens by 59.2%. On the external retest, both approaches achieved 2/11 strict successes, but Python attained a higher mean all-attempt composite score (0.565 versus 0.182). Managed XML retained a 31.0% output-token reduction, whereas total-token reduction was only 0.18% because common input observations dominated usage. The findings expose a trade-off between compact authoring and native semantic realization coverage. They motivate further study rather than establish general superiority or independent-source generalization.

Keywords: building information modeling; IFC; large language models; declarative authoring; model editing; token efficiency.

## 1. Introduction

A building information model encodes not only geometry but also object identities, attributes and relationships. A revision can require corresponding changes to hosted openings, spatial containment and boundaries. Natural-language authoring must therefore satisfy edit intent while preserving unrelated information.

An imperative workflow asks an LLM to synthesize both the desired design change and an executable sequence of modeling operations. A declarative alternative asks it to describe the resulting state, leaving the realization of differences to a trusted runtime. This division may reduce generation effort but relocates difficult semantic and geometric work to the compiler. The question is not whether XML syntax alone improves reasoning, but whether a compact managed representation provides an effective editing surface under the tested conditions.

This study contributes an empirical comparison of three authoring surfaces, a developmental factorial experiment separating reference and literal transport conditions, and an all-attempt analysis distinguishing output-token efficiency from native edit correctness. The experimental dialect is neither a normative BIXML specification nor a replacement for a general-purpose IFC authoring system.

## 2. Related work

### 2.1. Program-driven BIM authoring and evaluation

Text2BIM [1] generates executable BIM API programs through multiple cooperating agents and uses rule-checking feedback to refine early-stage building designs. This motivates native model verification but differs from the one-shot editing comparison studied here. IFC-Agent [6] also demonstrates schema-guided reasoning and dynamically composed tools for IFC querying and modification. In contrast, the direct arms of this study expose document state rather than model-callable BIM mutation functions.

BIM-Edit [2] supplies 324 editing tasks and an iterative Python execution baseline with at most 20 tool calls per task. BIBIMBAP [3] covers 100 CRUD tasks and evaluates task-specific existence, position, dimensions, integrity or retrieval, using a Python execution interface with at most 25 calls. Our capacity-selected BIM-Edit subset instead uses one-shot editing and an independent evaluator; it does not reproduce either official benchmark score. IfcGym and IfcEditBench [4] use transactional code execution (20 tool rounds) and separately verify relative validity, intent, dependency and preservation. Their training intervention and specification-based strict criterion allow alternative satisfactory IFC realizations and differ from the present developmental comparison. See the [primary-method verification addendum](primary_method_verification_20261205.md) for source sections and the operational metric crosswalk.

### 2.2. Source representation and efficiency

KIR [5] represents a building as a versioned typed source program lowered to host applications, with implementation-specific validation and witness checks. It is an important architectural precedent: neither treating BIM as source nor compactness of a higher-level representation is unique to this study. Its author abstract explicitly leaves the controlled comparison with direct host-code-writing agents unexecuted. This motivates empirical comparison of our distinct IFC-based workflows but does not establish novelty priority or an equivalent Revit experiment; the primary KIR full text remains to be verified. Iversen et al. [7] directly compare LLM information extraction from legacy IFC and JSON-based IFCx, while Jin et al. [8] examine querying and detecting changes using IFC-derived structured data. These studies establish that representation and LLM interpretability are existing research topics, although information retrieval and change detection do not by themselves evaluate executed IFC mutations.

Wang et al. [9] is a potential earlier direct IFC text-modification precedent. Its relevance is identified via the discussion in [7]; the primary method needs further review before a detailed architectural comparison or any claim about precedence. Cost-aware code generation for BIM retrieval is addressed by Koh et al. [10]. Abdelsalam et al. [11] evaluate production BIM workflows in Revit with economic telemetry and human verification. Thus neither source-based authoring nor recording token usage is claimed as a first.

### 2.3. Scope of the empirical contribution

This study compares a source-bound managed XML state, a fuller native graph state and executable Python across matched shared observations and one-shot editing conditions. It jointly examines strict edit outcomes, partial native score, failure stage and all-attempt token usage. The contribution is the observed trade-off between compact authoring, native semantic realization coverage and context overhead in these implementations, not the invention of a declarative BIM language or proof that XML syntax intrinsically improves LLM reasoning. Detailed source-access levels, comparison boundaries and unresolved full-text checks are recorded in the [related-work crosswalk](related_work_crosswalk_v0_1.md). This is a targeted narrative review, not a systematic priority search.

## 3. Methodology

### 3.1 Research questions

RQ1: How do authoring surfaces affect generated and total tokens under matched one-shot observations?

RQ2: How do the implemented pipelines differ in strict native correctness and external composite edit quality across all attempted tasks?

RQ3: How do reference documentation, literal edit transport and bounded semantic coverage affect observed results?

These are descriptive developmental questions, not a new confirmatory preregistration. The earlier protocol considered correctness, robustness, cost and task-dependent effects. Adverse results and original scoring remain intact.

### 3.2 Authoring surfaces

| Arm | Model-edited artifact | Trusted execution |
|---|---|---|
| D_MANAGED | Compact XML model state | Source-bound semantic diff and IFC mutation |
| D_FULL | Fuller native entity/resource graph XML | Graph reconstruction and native validation |
| I_NATIVE | Executable Python/IfcOpenShell | Reviewed isolated program execution |

Given immutable source S and instruction q, each arm receives common observations O(S) and its designated editable base. In D_MANAGED, a projection of S provides state M0; the accepted edited state M1 is compared by stable identities. A new managed definition expresses creation, absence of a previously managed definition expresses removal, and changed retained attributes or relations express updates. The compiler constructs native edits from the difference. Unmanaged source resources are intended to be preserved subject to the applicable checks. The projection is bounded and is not an independently lossless model.

D_FULL edits an explicit graph of native objects, relationships and resources, requiring references and identities to remain coherent. It tests another granularity of declarative authoring, not a universal IFC serialization standard. I_NATIVE generates actual Python code and may inspect the input and use permitted IfcOpenShell functionality during isolated execution. Neither direct arm exposes geometry operators, BIM mutation APIs or an opcode-based command bus to the model. The trusted compiler is outside the LLM loop.

The submission envelope is generic text editing, bound to filename and base digest. Line transport specifies original text positions; exact transport uses unique nonoverlapping literal anchors in the original base. Both produce the accepted final state or program, without automatic semantic repair.

### 3.3 Common observations and execution

All arms receive matched native and projected source observations, shared references and the task instruction, with arm-specific editable bases and authoring constraints. External observation metadata are masked. Grader target annotations, ground-truth IFC and private scoring inputs are not sent in the requests. Shared observation equality is checked by digest within each condition.

The recorded model is gpt-6-luna. One submission is permitted, with no model tool loop, repair, retry or execution feedback. The internal study uses low reasoning effort, a 20,000-token input cap and 6,000-token output cap. External requests use a 260,000-token input screen and 6,000-token output cap. Token counts are provider-recorded usage, not local reference estimates.

XML runs on a trusted host, Python in a pinned isolated worker; this is not execution-resource parity. V2 applies a 15-second native wall limit, a 180-second XML deadline check (not an interruptible sandbox), and a 262,144-byte final IFC cap to all arms. V1 export constraints were asymmetric. The tested representation, compiler, validation policy and runtime are bundled, so the effect of syntax alone cannot be isolated.

### 3.4 Internal developmental experiment

Twelve synthetic straight-wall creation task/source pairs recur in a 3 횞 2 횞 2 factorial: representation, reference bundle (legacy/current), and literal submission transport (line/exact). There are 144 attempts, 48 per representation, 12 per condition. A Williams design balances within-task positions and directed adjacencies, but cannot remove all provider drift. The reference change affects content and length, not only wording.

Developer controls passed 36/36 positive native results, rejected 24/24 negative controls, and admitted 72/72 submissions representing identical final states through both transports. These establish bounded engineering feasibility, not additional model successes. The evaluator is a source-relative native wall-creation surrogate. The 144 attempts are repeated conditions on 12 tasks, not 144 independent observations.

### 3.5 External developmental comparison

A 36-task BIM-Edit candidate roster was screened for local availability and source/request capacity. Eleven tasks entered the cohort, one separate smoke task remains excluded, 18 were capacity blocked and six were missing. The analyzed sample has four create, three delete and four update tasks and nine byte-distinct input sources. It is not representative of all 324 tasks or certified source-independent.

V1 uses the original strict graph compiler and bounded managed writer. V2 evaluates exactly the same tasks after diagnosing V1 and making separately versioned changes to inherited source-defect auditing, selected managed operations, Python API guidance and durable diagnostics. These jointly changed conditions preclude attribution to any single intervention. No original response or historical score was repaired; V2 is a developmental retest, not an independent replication.

### 3.6 Evaluation and analysis

The internal binary evaluator and the external composite evaluator differ. The latter is an independent IFC triple comparison, not the authors' official executable scorer. It compares original, predicted and reference IFC files, not the model's prose. The original BIM-Edit v3 method pools geometry across edited objects and uses oriented bounding-box IoU matching for semantic scoring and greedy graph alignment for topology. Our independent scorer uses one grader target, native GlobalId or nearest world-AABB-center association and scoped node/edge deltas; geometry uses deterministic native mesh sampling (384 points, seed 2607), and deletion evaluates target identity absence. Shared weights and decay parameters do not establish score equivalence. Unexpected collateral mutations halve semantic score and preclude strict success. Composite score is the arithmetic mean of geometry, semantics and topology; strict success requires each axis at least 0.98, clean collateral audit and no failure codes.

For n scheduled attempts, p confirmed passes and u unresolved outcomes, strict success bounds are [p/n, (p+u)/n]. Defined pipeline failures receive zero. Unknown scores range from zero to one, yielding corresponding mean all-attempt score bounds. These are identification bounds, not confidence intervals. Output and total token reduction are separately computed as 1 minus managed tokens divided by Python tokens, over all attempts. Reasoning is included in output tokens. Pairing is by task and condition; repeated external tasks and internal conditions are not independent samples. No pooled accuracy, confirmatory significance or noninferiority claim is made.

The [methods and reproducibility supplement](methods_reproducibility_supplement_v0_1.md) provides the implemented scorer equations, target matching, preservation limits, frozen artifact hashes, runtime asymmetries and offline commands.

## 4. Results

<!-- BEGIN GENERATED TABLES -->
**Table 1.** Strict outcomes and all-attempt usage. Bounds are not confidence intervals.

| Study | Arm | Confirmed pass / n | Unresolved | Strict bounds (%) | Mean ITT bounds (%) | Output tokens | Total tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| Internal | Managed XML | 46/48 | 0 | 95.83 | — | 17,079 | 326,295 |
| Internal | Python | 38/48 | 3 | 79.17–85.42 | — | 41,862 | 351,782 |
| Internal | Full XML | 29/48 | 0 | 60.42 | — | 77,202 | 386,218 |
| External V1 | Managed XML | 2/11 | 0 | 18.18 | 18.18 | 6,662 | 2,001,794 |
| External V1 | Python | 1/11 | 4 | 9.09–45.45 | 29.82–66.18 | 10,988 | 2,006,311 |
| External V1 | Full XML | 0/11 | 0 | 0.00 | 0.00 | 14,650 | 2,010,529 |
| External V2 | Managed XML | 2/11 | 0 | 18.18 | 18.18 | 7,776 | 2,022,752 |
| External V2 | Python | 2/11 | 0 | 18.18 | 56.47 | 11,276 | 2,026,443 |
| External V2 | Full XML | 0/11 | 0 | 0.00 | 4.85 | 14,286 | 2,030,009 |

**Table 2.** Managed XML relative to Python, all attempts retained.

| Study | Output reduction (%) | Total reduction (%) | Strict difference bounds (pp) | Mean ITT difference bounds (pp) |
|---|---:|---:|---:|---:|
| Internal | 59.20 | 7.245 | 10.42–16.67 | — |
| External V1 | 39.37 | 0.225 | -27.27–9.09 | -48.00–-11.64 |
| External V2 | 31.04 | 0.182 | 0.00 | -38.29 |

**Table 3.** V2 operation-level mean ITT scores (descriptive; small subgroups).

| Operation | Tasks | Managed XML | Python | Full XML |
|---|---:|---:|---:|---:|
| create | 4 | 0.000 | 0.237 | 0.000 |
| delete | 3 | 0.333 | 0.922 | 0.000 |
| update | 4 | 0.250 | 0.624 | 0.133 |
<!-- END GENERATED TABLES -->

![Confirmed strict editing successes and unresolved outcome bounds across the three studies](figures/fig_strict_success.svg)

**Figure 1.** All-attempt strict success by study and arm. Gray extensions denote identification bounds for unresolved outcomes, not confidence intervals. Internal and external strict criteria differ; V1 and V2 reuse the same tasks.

### 4.1 Internal experiment

Managed XML achieved 46/48 confirmed passes versus Python's 38/48, with three Python outcomes unresolved. Even assigning all three unknown outcomes success leaves a managed advantage of 5/48. Across 48 repeated condition-level pairs, both passed in 36, managed alone in seven, Python alone in two, and three pairs were unresolved. Under current references and exact transport, managed succeeded in 12/12, Python in 10/12 and full XML in 9/12, with 3,429, 9,097 and 13,731 output tokens respectively. These results concern the narrow supported task family.

### 4.2 External comparison

In V1, the Python mean-score lower bound already exceeds the managed mean even if every unknown score is zero. V2 resolves all 33 outcomes: managed and Python have two strict successes each, only one shared. Python achieves higher composite scores in six tasks, managed in one, with four ties. Equal strict counts do not establish equivalent accuracy. Managed strict and mean scores remain unchanged from V1; full XML yields one partially correct result but no strict passes. Python produces eight scored IFCs compared with five in V1, but the V1 unresolved bounds encompass the V2 strict and mean values.

V2 managed has three submission rejections, five compiler rejections and three scored IFCs; full XML has seven submission and three compiler rejections and one scored IFC. Python admits eleven scripts, of which two raise confirmed exceptions, one exceeds the time limit and eight produce scored IFCs. These are pipeline-level failures, not uniformly attributable to model reasoning.

![External V2 mean composite score by operation](figures/fig_v2_composite.svg)

**Figure 2.** External V2 composite scores including defined pipeline failures. Operation subgroups contain only three or four tasks each.

![External V2 pipeline stages by authoring arm](figures/fig_v2_pipeline.svg)

**Figure 3.** Terminal pipeline stages across eleven attempts per arm. A scored native output is not necessarily a strict success.

### 4.3 Token efficiency

The managed output-token advantage persists in all three studies: 59.2% internally, 39.4% in V1 and 31.0% in V2. External total-token savings are only 0.23% and 0.18%; common input observations account for more than 99% of tokens. Reduced generation does not itself prove lower latency or cost.

![Managed XML relative output and total token savings](figures/fig_token_savings.svg)

**Figure 4.** All-attempt token reductions relative to Python on a common percentage scale. External input observations dominate total usage.

## 5. Discussion

The controlled internal study demonstrates the feasibility of compact declarative authoring for a bounded supported edit. The model can describe the wall state without synthesizing every native operation. It is not established whether fewer output tokens arise from easier reasoning or simply shorter serialization.

External results reveal a coverage trade-off: compact states or their compilers may not express or safely realize required dependencies, fuller graphs require explicit resource/reference bookkeeping, and native programs offer greater flexibility but can fail at APIs or execution budgets. These are properties of the tested pipelines, not inherent properties of XML or Python. Future work should expand the managed semantic boundary with explicit dependency realization and opaque-resource preservation, then evaluate that coverage on independently frozen tasks.

Large matched observation bundles deliberately reduce information-access differences, yet dominate external token budgets. Task-local retrieval or incremental context might improve practical efficiency, but neither was tested here; future comparisons must give both paradigms equivalent access to information.

The V2 terminal-stage distribution (Figure 3) illustrates why conditional analysis restricted to scored outputs would obscure a central limitation. Eight managed submissions were rejected at admission or compilation, whereas eight Python submissions reached the independent native evaluator. Rejection at a particular stage does not identify a unique cause, and the relative counts do not establish how either representation would perform with a different compiler, model or resource policy. The experiment measures the implemented workflows, including these failures.

### 5.1 Threats to validity

Internal validity is limited by differing runtime policies, coupled compiler functionality and post-hoc V2 changes. Construct validity is limited by differing internal and external scorers, a single reference IFC that may exclude alternative valid realizations, and the distinction between partial correctness and strict success. Neither metric establishes construction-code compliance. External validity is limited by a single recorded model, small repeated task sets, capacity selection and unverified source independence.

An additional nine-task candidate cohort was selected without consulting answer geometry or observed scores. All eighteen files matched publisher byte identities; nevertheless seven new sources shared element GUIDs with prior cached models, all shared spatial GUIDs, and the remaining two shared element GUIDs with each other. One request exceeded the input cap. These are lineage-risk indicators, not proof of identical geometry. The 27 planned attempts were never launched. Other benchmark protocols cannot be silently substituted. A confirmatory claim requires independent source families, separately prepared/reviewed references, rights and capacity clearance, and prespecified cluster-level analysis.

The internal oracle also requires exact preservation of selected native STEP records and a specific wall mesh structure; equivalent alternative IFC encodings can be rejected. The external evaluator measures a bounded product/relationship subset, so passing it cannot prove complete native semantic preservation. The [claim audit and proposed independent-source study](validity_and_followup_v0_1.md) records the allowable interpretations and a blocked prospective design; source stewardship, rights, independently sealed references, model settings, sample size and budget are not yet finalized.

The metadata-only [independent-source feasibility review](independent_source_feasibility_20261205.md) finds that available multi-project educational IFC datasets use older schemas, while inspected IFC4x3 office archetype variants share one architectural base. Neither supplies a verified independent cohort under our current gates. The [precision and budget scenarios](independent_source_precision_budget_20261205.md) are conditional planning calculations rather than a finalized roster, power result or launch authorization. Any future cross-schema study must be versioned separately and frozen before independent holdout access.

## 6. Conclusion

Directly edited compact XML reduces output tokens and achieves good correctness for tested simple supported edits. In the external developmental comparison it retains a generation advantage but not a mean-quality advantage. Authoring representation, semantic realization coverage and context budget must be evaluated together. The findings motivate further engineering and independent evaluation rather than demonstrate a universally superior or production-ready BIM language.

## Data and code availability (draft)

Versioned manifests, digests, per-task results and read-only verification scripts are retained in the experimental repository. Raw source/reference IFCs and model responses remain private pending rights review. The main evidence contains 210 generation attempts (144 + 33 + 33), not 210 independent tasks. The separate [exploratory disclosure](exploratory_experiment_disclosure_20261203.md) reconciles 91 additional attempts across seven named cohorts, including adverse results and the P0 model-selection deviation; this is not an exhaustive provider ledger or a pooled accuracy denominator. Reproduction of the analysis does not require candidate re-execution or new API calls. Public release is not yet approved.

## References (provisional)

[1] Du, C., Esser, S., Nousias, S., Borrmann, A. Text2BIM: Generating Building Models Using a Large Language Model-based Multi-Agent Framework. arXiv:2408.08054 (2024 preprint). https://arxiv.org/abs/2408.08054. Journal version: https://doi.org/10.1061/JCCEE5.CPENG-6386.

[2] Nithyanantham, B. K., Kujat, C., Sesterhenn, T., Telgmann, S., Nedungadi, A., Plönnigs, J., Bartelt, C., Lüdtke, S. BIM-Edit: Benchmarking Large Language Models for IFC-Based Building Information Modeling. arXiv:2606.20146v3 (2026). https://arxiv.org/html/2606.20146v3. Cited article version; historical task manifest unchanged.

[3] Kujat, C., Nithyanantham, B. K., Telgmann, S., Sesterhenn, T., Ploennigs, J., L체dtke, S., Bartelt, C. BIBIMBAP: A Benchmark for Instructional BIM-Based Automated Programming. arXiv:2611.09933 (2026). https://arxiv.org/abs/2611.09933. EC3 DOI: https://doi.org/10.35490/EC3.2026.271.

[4] Zhang, J., Luo, Y., Dan, Y., Li, Y., Wang, B. Learning to Edit IFC Building Models: Verifiable Checkers as the Training Signal for Dependency-Aware Editing Agents. arXiv:2611.22307 (2026). https://arxiv.org/abs/2611.22307.

[5] Kuklev, D. A Building as a Repository: KIR, a Typed Intermediate Representation for Agent-Authored Building Information Models. arXiv:2609.14578 (2026). https://arxiv.org/abs/2609.14578.

[6] Gao, Y., Hu, F., Chai, C., Weng, Y., Li, H. Multi-agent framework for schema-guided reasoning and tool-augmented interaction with IFC models. Automation in Construction 186 (2026), 106888. https://doi.org/10.1016/j.autcon.2026.106888.

[7] Iversen, O., Hjelseth, E., Fauth, J., Huang, L. Automating Building Model Preparation: A Comparison of LLM Performance on IFC-4x and IFC-5x. 2026. https://doi.org/10.1007/978-3-032-18226-5_8.

[8] Jin, S., Kim, D., Lee, J., Lee, D. Evaluating large language models (LLMs) for semantic interpretation of IFC-based BIM data. Automation in Construction 185 (2026), 106879. https://www.sciencedirect.com/science/article/pii/S0926580526001202.

[9] Wang, J., Yang, Q., Chen, Y. A Large Language Model-based Approach for Automatically Optimizing BIM. Chinese Control Conference (2024), 8518–8523. https://doi.org/10.23919/CCC63176.2024.10661504. Primary method review pending.

[10] Koh, P. T., Xue, H., Ma, J., Cheng, J. C. P. Cost-effective and minimal-intervention BIM information retrieval via condensed multi-LLM agent code generation. Automation in Construction 181 (2026), 106585. https://www.sciencedirect.com/science/article/abs/pii/S0926580525006259.

[11] Abdelsalam, M., Ashmawi, A., Nguyen, P. H. D. Benchmarking Large Language Models on Production BIM Workflows Using Agentic Automation. Buildings 16(21) (2026), 4183. https://doi.org/10.3390/buildings16214183.
