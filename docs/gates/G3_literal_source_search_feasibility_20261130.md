# G3 — Shared literal source search feasibility (2026-11-30)

Issue #247 / draft PR #250. Prospective offline candidate only. The historical 36/108-slot one-shot plan, source rights, dataset, scorer and approved budgets remain unchanged. No model invocation, external source transfer, new corpus, official score or GT. Existing Windows checkout.

## Source-only search contract

Added SearchableSourceBundle and OfflineSearchTranscript in src/runner/literal_source_search_candidate.py. All arms have the same three immutable source documents, public task and literal read/search affordance; editable targets and arm guidance remain different. Search is case-sensitive literal OR substring matching within original lines, no regex, no BIM API, no task parser in the search function, no semantic ranking, no hidden hints, no graph traversal, no mutation. A batch contains 1–6 queries, each specifies filename, 1–32 unique nonempty literal terms (128 UTF-8 bytes each), start cursor and limit (1–64). Original line order, exact line indices and raw text, immutable source SHA, count of matches from cursor, explicit next_start if more matches. A response over 32768 serialized UTF-8 bytes is rejected, not silently truncated. Only the original three filenames are allowed; no arbitrary paths. Ordinary bounded line reads remain available. Same cumulative 32-call limit for both. Each search/read adds a full rendered request including prior history; complete request/response reference counts accumulate against 20000 input / 6000 output. Failed responses are charged where measurable; no retry or evaluation feedback. One final text submission; actual native execution and model launch remain disabled. This is a new multi-request candidate, not approved under the previous one-shot protocol.

## Fixed developer retrieval policy and actual reference measurement

Same lexical calibration policy on previously exposed public WIN-UPD-DIR-A-002, DOR-DEL-DIR-A-001, WAL-CRE-SPA-A-003. First batch searches literal IFC GUIDs extracted from public instruction in all three files. Second batch searches full.xml with literal id="N" and #N terms derived from the first batch's full.xml hits, in occurrence order, uniformly capped at 32 terms and 32 returned lines. This is a developer-client policy only, not a hidden server feature. Reverse #N substring may match a longer ID; no semantic filtering. No task-specific manual reference choices. First pages all complete. Second pages return 14/14, 32/33 and 32/47 respectively; continuation is explicit. The policy is fixed and exact reference requests constructed before loading independently authored developer final-state controls. No answer, target footprint, GT or scoring data enters search.

Both local cached tiktoken 0.8.0 reference encodings from previous audit. Complete rendered JSON requests including cumulative history, not provider chat/token framing. All nine case-arm combinations admit both searches under 20000 reference input and 6000 reference search-response output tokens for both encodings. Exact measured counts are also replayed through the actual OfflineSearchTranscript admission gate. Search-only outputs do not include any final authored answer; no model output or task success measured.

| Case | D_FULL input o200k | D_MANAGED input o200k | I_NATIVE input o200k | D_FULL footprint | D_MANAGED footprint |
|---|---:|---:|---:|---:|---:|
| WIN-UPD-DIR-A-002 | 10128 | 10125 | 10902 | 1/1 | 1/1 |
| DOR-DEL-DIR-A-001 | 13854 | 13857 | 14637 | 14/37 | 2/2 |
| WAL-CRE-SPA-A-003 | 14883 | 14898 | 15663 | 1/5 | 0/4 |

Footprint = original lines changed/deleted by an existing independently authored XML control, plus both available adjacent original lines for pure insertion positions, via literal line diff. Computed after search, against actually admitted search results in the editable representation; no answer lines are used to select queries. All existing native developer reference controls and surrogate comparisons rerun and pass. Complete footprint in three of six declarative case-arm combinations only. Even a complete footprint is NOT proof that geometry, references, units, semantic constraints or sufficient task context were observed. Missing footprint lines are a failure of this retrieval policy, not an LLM failure or proof no other search can succeed. No comparable native-Python footprint is defined because the imperative arm starts from blank code. No final model submission or official scoring, no live performance parity.

Report reports/g3_literal_search_feasibility_20261130.json, contains only counts, source SHA, encoding hashes and case metadata, no retrieved text or answers. SHA256 b3c410e8ee3167bc70d1f894c3cd037114f8b1113c84be02553ae3d9ec5a38dd.

## Reproduce

    .\.venv\Scripts\python.exe -m unittest -q tests.test_literal_source_search_candidate tests.test_matched_source_access_candidate tests.test_one_shot_text_transport tests.test_three_arm_candidate_contract
    $tp=(python -c 'import sys; print(sys.executable)')
    .\.venv\Scripts\python.exe tools/measure_literal_search_feasibility.py --tokenizer-python $tp --check-report

## Next

Improve the generic, task-independent retrieval policy and reduce repeated source/spec context cost without concealing input information or silently changing token accounting. Consider a prospectively specified compact shared catalog, general lexical batching and source-coordinate discovery, then repeat the footprint/independent native controls and measure actual final submission budgets. Do not assume footprint sufficiency, turn the search into a BIM authoring API, or tune against held-out targets. Register model-specific provider rendering, resource limits and multi-request protocol before live runs. Common executor/evaluator, original asset rights, missing inputs, official scorer, model selection and paid approval remain blocked.
