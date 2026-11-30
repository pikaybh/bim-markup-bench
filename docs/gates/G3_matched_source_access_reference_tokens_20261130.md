# G3 — Matched source access and local reference-token gate (2026-11-30)

Issue #247 / Draft PR #250. Prospective offline candidate, not a registered change to the old 36/108-slot one-shot plan. No provider invocation or source transfer, no model selection, new corpus, GT or official score.

## Source access and treatment

All arms receive the same sanitized public task, source SHA, catalog of three immutable literal source documents, and common guidance: full.xml (editable-view standalone v3, complete native entity state), managed.xml (source-backed projection), input.ifc (original native UTF-8 STEP text). Each catalog entry has exact bytes, SHA and LF line count. The writable initial target building.xml is exactly full.xml or managed.xml respectively, or empty solution.py for I_NATIVE; only arm-specific authoring guidance and native API notes differ. I_NATIVE code is not executed here. This is a proposed identical source-text access opportunity, not a proof of equivalent effective information or model/tool performance. The full/static comparison intentionally includes redundant encodings; retaining native/managed/full text is a conservative common-information control. No task-specific selection, semantic query, target lookup, hidden solution, filesystem path, BIM function or network capability is exposed.

The current one-shot candidate must fit the complete serialized input. For a *separately proposed* source-read-before-submit design, all arms may request only literal line ranges in the three source files; same 32 reads, 256 lines and 32768 response text bytes per read. No truncation, no paths or arbitrary access, same immutable hashes; all source bytes are reconstructible from valid ranges when no accounting limit applies. Each next request includes the complete previous transcript; count its entire serialized text, not just the newly read page. Cumulative input ceiling 20000; cumulative literal model-authored output ceiling 6000; one final 32768-byte submission. A rejected model response also consumes output budget where countable; invalid/oversize UTF-8 marked unmeasurable, no next request. No retries or evaluation feedback. Offline text acceptance is not final XML/AST/native validation. This is NOT an implementation of actual provider chat messages, tool calls, deadline/killable worker or model inference. Extra read calls require a prospectively registered protocol decision; never silently interpret these as allowed under the old one-shot plan.

## Actual reference tokenizer measurement

The research venv has no tokenizer; Windows system Python already had tiktoken 0.8.0. Public vocabulary tables initialized locally, then worker ran cache-only with network/fetch fallback disabled. Fingerprint exact regex, special tokens and ordered merge ranks (see report). No IFC data leaves the Windows host. Counts use encode_ordinary on literal source text and exact local JSON serialization, NOT any selected model's actual provider framing, reasoning tokens, or billed usage.

| Exposed original case | full.xml cl100k/o200k | managed.xml cl100k/o200k | input.ifc cl100k/o200k | complete shared D_FULL JSON cl100k/o200k |
|---|---:|---:|---:|---:|
| WIN-UPD-DIR-A-002 | 103372 / 99569 | 2107 / 2078 | 68948 / 69275 | 191958 / 191294 |
| DOR-DEL-DIR-A-001 | 93892 / 90380 | 1453 / 1431 | 62447 / 62825 | 174326 / 173801 |
| WAL-CRE-SPA-A-003 | 73681 / 70924 | 1168 / 1143 | 49061 / 49398 | 137525 / 137152 |

All nine complete shared static arm requests exceed 20000 for BOTH reference encodings. Even raw full.xml alone exceeds 3.5x ceiling; raw native IFC alone also exceeds it. This is a strong reference-budget blocker, not proof that an unselected tokenizer has the same count. Catalog-only and deterministic first 32 lines of full.xml measured separately; initial + full repeated request totals o200k 6188–7378 across nine arms, including common spec. The first page is not a task solution and no evidence that enough useful context fits. No claim that a read protocol solves all tasks under budget. Complete report stores hashes/byte and token counts only, no source text. SHA256 4327586b2c3a99d1ebdbc89991af166721e05200a3229d22ecb01d7f699c1c60.

## Reproduce on Windows

    .\.venv\Scripts\python.exe -m unittest -q tests.test_matched_source_access_candidate tests.test_one_shot_text_transport tests.test_three_arm_candidate_contract
    $tp=(python -c 'import sys; print(sys.executable)')
    .\.venv\Scripts\python.exe tools/measure_three_arm_observations.py --tokenizer-python $tp --check-report

The synthetic counter tests exercise exact boundaries, repeated history, invalid or rejected response accounting and no retry, not model tokenizer evidence. The real report separately uses pinned BPE references. Reproducible report requires the cached vocabularies and exact package. No changes to existing venv/dependencies, frozen config, scorer or cohort.

## Next decision

The static matched observation arm is blocked by the existing input cap on these reference encodings. Before selecting a live model, compare a prospectively specified bounded read/search workflow with no privileged hints, actual model-specific rendering/tokenizer and complete provider usage receipts, or explicitly register an alternative context budget/design. Do not drop hard cases or silently increase budgets. The two read surfaces, source rights, model snapshot, actual sandbox, common executor and evaluator integration, missing inputs and official scorer remain unapproved. No scientific trial readiness promoted.
