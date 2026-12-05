# Related-work crosswalk and novelty boundary — v0.1

2026-12-05; issue #255. Targeted literature review, not a systematic
review or proof of priority. Sources accessed on 2026-12-05. Full article
HTML was accessible for Text2BIM v2, Iversen et al. and the production
BIM benchmark. Other entries distinguish author abstract, publisher
abstract and indexed body passages from full text. Direct arXiv HTML
for BIM-Edit, BIBIMBAP, IfcGym and KIR was inaccessible in this session.
No external IFCs, benchmark answers or grading source downloaded.

## Core literature

| Work and stable source | Evidence inspected | Authoring surface and evaluation | Relationship to this study |
|---|---|---|---|
| Du et al., Text2BIM, [arXiv v2](https://arxiv.org/html/2408.08054v2), [journal DOI](https://doi.org/10.1061/JCCEE5.CPENG-6386) | Full HTML, sections 2, 4, 6.1 and Appendix E | Multiple agents produce imperative authoring API programs; rule feedback drives iterative refinement; early-stage generation, 25 prompts, three models, three repeats | Different intervention (agentic generation and repair versus one-shot editing); use as API-oriented precedent, not comparable accuracy baseline. |
| Nithyanantham et al., BIM-Edit, [arXiv](https://arxiv.org/abs/2606.20146), [task catalog](https://huggingface.co/datasets/BIM-Edit/BIM-Edit-Tasks) | Author abstract and dataset description; version-dependent bibliographic fields need review | 324 edits across creation, update and deletion; direct, spatial and topological instructions; 11 realistic buildings and 36 synthetic scenes | Supplies task family; our 11-task developmental subset and independent scorer are not an official 324-task replication. |
| Kujat et al., BIBIMBAP, [EC3 DOI](https://doi.org/10.35490/EC3.2026.271), [preprint](https://arxiv.org/abs/2611.09933) | Publisher abstract and indexed preprint body passage (p. 6) | 100 curated CRUD tasks with task-specific tests; code execution pipeline | Includes read tasks; our earlier 45-edit XML-only exploratory cohort was not a paired replication. |
| Zhang et al., IfcGym / IfcEditBench, [arXiv](https://arxiv.org/abs/2611.22307) | Author abstract and indexed method passage (p. 4); full text not retrieved in this session | Executable code and transactional tool environment; validity, intent, dependency and preservation checkers used for training; 1,990 edits across 13 held-out projects reported by authors | Strong precedent for dependency and preservation evaluation; training intervention and checker definitions differ. Do not compare their reported strict rate with ours. |
| Kuklev, KIR, [arXiv](https://arxiv.org/abs/2609.14578) | Author abstract and indexed supplementary material; full text not retrieved | Typed source program in a versioned repository lowered to a host; pinned Revit implementation and witness/refusal checks; author reports source character compression versus emitted C# | Closest architectural precedent; source-of-truth, versioning, typed state and compactness are not novel in themselves. Our measured comparison is LLM usage and scored IFC edit outcomes across three authoring surfaces, not deterministic emitted-code compression. |

## Expanded related work: representation, direct edits and cost

| Work | Access and finding | Novelty constraint |
|---|---|---|
| Iversen, Hjelseth, Fauth and Huang, Automating Building Model Preparation: A Comparison of LLM Performance on IFC-4x and IFC-5x, [DOI](https://doi.org/10.1007/978-3-032-18226-5_8) | Full publisher HTML sections 3–5: 21 extraction questions, raw legacy IFC and JSON-based IFCx, two example models; 126 versus 146 correct responses across tested conditions. Larger model excluded for context capacity. | Direct comparison of BIM data representation and LLM performance already exists. Distinguish retrieval accuracy from state-changing edits and native IFC artifact preservation. Do not generalize the authors' retrieval results to editing. |
| Jin et al., Evaluating large language models (LLMs) for semantic interpretation of IFC-based BIM data, [publisher](https://www.sciencedirect.com/science/article/pii/S0926580526001202) | Indexed publisher abstract: IFC-derived JSON supports question answering and detecting changes between models; full article unavailable in this session. | Detecting differences is not executing an edit. No claim that structured input or IFC-derived JSON is new. |
| Wang, Yang and Chen, A Large Language Model-based Approach for Automatically Optimizing BIM (2024), [DOI](https://doi.org/10.23919/CCC63176.2024.10661504) | Bibliographic record and secondary description in Iversen et al., section 2. Primary method not inspected. Reported extraction and rewriting of a limited IFC text segment. | Potential direct state-editing precedent; priority claim forbidden pending primary full-text verification. Do not infer whole-document scope or comparative performance. |
| Gao et al., IFC-Agent, [DOI](https://doi.org/10.1016/j.autcon.2026.106888), [institutional record](https://ira.lib.polyu.edu.hk/handle/10397/118858) | Author abstract and indexed case-study passages: schema traversal, dynamic tool composition and field modification. | IFC modification and schema-guided semantic reasoning already established topics. Our direct arm excludes agent-callable mutation tools. |
| Koh et al., ARCBIM, [publisher](https://www.sciencedirect.com/science/article/abs/pii/S0926580525006259) | Publisher abstract: cost-oriented code generation for BIM information retrieval. | Cost/efficiency research is not novel by itself; compare all-attempt output and total tokens for mutations specifically. |
| Benchmarking Large Language Models on Production BIM Workflows Using Agentic Automation, [publisher](https://www.mdpi.com/2075-5309/16/21/4183) | Full HTML, sections 2, 3 and 6: live Revit workflows, four tracks, ten models and logged economic telemetry; human adjudication limitations. | No claim of first token or cost measurement in BIM. Different task family, toolchain and human evaluation. |

Search terms included combinations of BIM/IFC, LLM, declarative/state
editing, XML/JSON, representation comparison, code generation, benchmark,
and direct IFC text editing. Snowballing from the two accessible full
articles identified Wang, Gao, Jin and Koh. This is a bounded narrative
review, not exhaustive coverage of databases, non-English work or software
releases. Before submission, retrieve primary full text of the four
unavailable core preprints and Wang/Jin/Gao/Koh, check exact revisions
and complete bibliographic records. Do not reproduce publisher numerical
results as our own. BIM-Edit's indexed v3 author list differs from older
records (including Ashwin Nedungadi); verify chosen cited version before
finalizing the author list.

## Proposed contribution language for manuscript integration

Prior work spans program-driven BIM authoring, native IFC task benchmarks,
typed source representations, and comparisons of language-model interpretation
of alternative BIM data formats. This study narrows the question to the
observed behavior of three implemented one-shot IFC-editing pipelines:
a source-bound managed XML state, a fuller native graph state, and executable
Python. The comparison jointly examines strict editing outcomes, partial
native score, failure stage, and all-attempt input and output token use
under matched shared source observations. The developmental evidence shows
that a more compact editable state reduces generation tokens, but native
realization constraints and observation overhead can eliminate the expected
end-to-end quality or total-token advantage. Neither the architecture nor
the data support a first-ever declarative BIM, universal syntax advantage,
or official leaderboard claim.

This paragraph is proposed replacement framing, not yet a final integrated
journal manuscript. Cite primary works at their respective claims and
retain the negative external result.
