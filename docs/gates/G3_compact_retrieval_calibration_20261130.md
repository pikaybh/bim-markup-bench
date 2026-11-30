# G3 — Compact common-source retrieval calibration (2026-11-30)

Issue #247 / Draft PR #250. Prospective offline candidate, not an approved change to the historical one-shot plan. Existing Windows checkout. No model/provider invocation, new source exposure, external transfer, GT or official score.

## Changes

Added `CompactSourceBundle` and `CompactReadTranscript`. Exact original three source documents and writable targets remain unchanged. Prior common guidance, search guidance, and full managed language specification are preserved in immutable language.md; native API notes in python.md. Both references are accessible to all three arms. This moves previously inline guidance to on-demand retrieval, not identical immediately visible information. Compact common instructions describe the new batch format and limits. The archived guidance describes its previous protocol; the new batch contract controls this candidate.

Search and range reads can be batched in one response: up to 6 queries, 32 unique terms/query, 64 hits/query, 8 ranges and 256 lines/range, 32768 serialized response bytes and 32 calls total. Literal or token-boundary matching (ASCII alphanumeric/_/$), case sensitive, escaped regex internally; no user regex or semantic query. Original source lines and indices, SHA, pagination, no repair, target ranking, or native BIM command. Full repeated history still charged against 20000 input / 6000 output; final submission cap unchanged 32768 bytes; one attempt. Native notes now equally available, not I-only inline. No provider renderer, executor or approval.

## Source-only calibration policy

Fixed across the three already exposed cases and all arms. First batch searches public instruction GUIDs in full.xml, the literal closing section tags, and reads managed.xml in full when <=64 lines and <=8192 bytes (otherwise first 32 lines). Second batch searches lexical forward/reverse reference strings from first GUID hits (max 32 distinct terms), with exact token boundaries, and reads one adjacent line on each side of discovered closing section tags. Third alternative searches fresh lexical terms from second hits, capped identically. No reference solutions consulted to select these queries; this is a developer-client policy, not an automatic BIM graph query in the server. It is calibrated on previously exposed cases, not a held-out generalization test. The same policy need not be optimal for all tasks, and no native IFC or reference documentation was read in this calibration. All files remain available. Reference notes deferred to on-demand access may cost additional tokens, so the observed savings are not a proof of equivalent information consumed.

After all retrieval plans and request texts constructed, reran prior independent native developer control tests and captured the six independently authored final XML documents. Compute original edit footprint (changed/deleted lines and insertion neighbors) separately. Replay the developer-authored literal final submission through actual cumulative text transport. Exact accepted final bytes equal existing developer final XML, whose IFC outputs independently passed comparator and source-relative surrogate in capture. No model-authored solution, no native final Python envelope measured. Replay acceptance is budget/transport evidence, not proof of observed context sufficiency.

## Actual reference token results

Same pinned cached tiktoken 0.8.0 cl100k_base and o200k_base reference encodings, exact rendered JSON text, not provider usage. Two-round alternative: all nine case-arm combinations fit both reference input caps. Six XML developer final submissions also fit both reference output/byte caps. o200k:

| Case | Arm | Previous input | Compact input | Required lines old/new | Combined search + final output |
|---|---|---:|---:|---|---:|
| WIN-UPD-DIR-A-002 | D_FULL | 10128 | 9321 | 1/1 -> 1/1 | 373 |
| WIN-UPD-DIR-A-002 | D_MANAGED | 10125 | 9318 | 1/1 -> 1/1 | 342 |
| WIN-UPD-DIR-A-002 | I_NATIVE | 10902 | 9321 | n/a | not measured |
| DOR-DEL-DIR-A-001 | D_FULL | 13854 | 10773 | 14/37 -> 15/37 | 718 |
| DOR-DEL-DIR-A-001 | D_MANAGED | 13857 | 10776 | 2/2 -> 2/2 | 342 |
| DOR-DEL-DIR-A-001 | I_NATIVE | 14637 | 10782 | n/a | not measured |
| WAL-CRE-SPA-A-003 | D_FULL | 14883 | 11167 | 1/5 -> 5/5 | 1135 |
| WAL-CRE-SPA-A-003 | D_MANAGED | 14898 | 11182 | 0/4 -> 4/4 | 481 |
| WAL-CRE-SPA-A-003 | I_NATIVE | 15663 | 11173 | n/a | not measured |

Complete edit footprint rises from 3/6 to 5/6. It is a coordinate proxy only; geometry/context sufficiency remains unproven. D_FULL door deletion still misses 22/37 required lines. Three-round alternative: all nine combinations rejected on BOTH encodings (planned o200k input 20037–20605, cl100k 20069–20785); rejected third action output counted, final cannot be submitted. No automatic early-stop based on known answer. The compact two-round output replay for incomplete door footprint must NOT be interpreted as a successful retrieval-driven solution.

Report `reports/g3_compact_retrieval_calibration_20261130.json`, SHA256 16837120bf464b398199835e1e0f910d9183dfa997f6f7e5a3db46544654093d. Contains aggregate counts/hashes and metadata, no source rows or answers.

## Reproduce

    .\.venv\Scripts\python.exe -m unittest -q tests.test_compact_source_access_candidate tests.test_literal_source_search_candidate tests.test_matched_source_access_candidate tests.test_one_shot_text_transport tests.test_three_arm_candidate_contract
    $tp=(python -c 'import sys; print(sys.executable)')
    .\.venv\Scripts\python.exe tools/measure_compact_retrieval.py --tokenizer-python $tp --check-report

## Remaining decisions

Avoid further case-specific retrieval tuning on the three exposed controls. A general, prospective source-only access policy and provider-specific rendering/model must be registered. Compare compact on-demand references vs inline guidance and account for reference retrieval when used; measure missing dependency coverage without target-informed search. The repeated-history cap is a real constraint. Do not invent successful model tasks or treat compact reference text counts as provider usage. Integrate a common executor/evaluator for owned synthetic offline controls, then independently assess rights, missing sources, official scorer, sandbox, budget and actual model admission. Existing frozen 36/108 draft unchanged.
