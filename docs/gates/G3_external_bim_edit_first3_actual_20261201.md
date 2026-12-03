# External BIM-Edit first three — actual matched results and continuation

2026-12-01 KST. Issue #247 / draft PR #250. User explicitly approved first eligible Create, Delete, Update tasks, 9 slots, estimated USD 0.60 ceiling. Retain all results and do not repeat completed calls.

Source screen SHA 25b082663a227ecb8db683065ddb989e9766a2407643bf0e5e4222b0386f8bfc. Publisher identity SHA f3b019611d5d83145dea98b5b31f2f1a6f3a8690b3b5b7886feff0e5b4b8bd12. First tranche scope ab6fb2800d7c442f42f4f0a985261fe7959d917c4e257097d16ed6eb84cf172d. Original collection-only approval SHA e05c6e72553a7a5dbb14143d273952c674679112a33efac8ffb4de7b9330d7eb. No request or source change from the 33-slot plan. Same mask, current references, exact literal transport, GPT-6 Luna low reasoning, 260k/6k token limits.

## Actual results

| Task | D_MANAGED | I_NATIVE | D_FULL |
| --- | ---: | ---: | ---: |
| WIN-CRE-DIR-A-001 | 0 | 0.041957332356916406 | 0 |
| DOR-DEL-DIR-A-001 | 1 | 0 | 0 |
| WIN-UPD-DIR-A-002 | 1 | 0.5337977616475135 | 0 |
| Mean ITT | 0.6666666667 | 0.1919183647 | 0 |
| Strict success | 2/3 | 0/3 | 0/3 |
| Output tokens | 1739 | 2663 | 3348 |

Nine actual count and nine actual generation calls; 5 submitted texts admitted, 4 rejected; 4 native IFCs graded, one admitted full XML failed compilation; two strict passes, seven failures, zero unresolved. The Python candidates were reviewed against their exact AST/call/import/path evidence and SHA, then executed only in the pinned isolated worker with source and task mounts, no GT or credentials, no network. Two scripts executed, two native IFCs produced. No model response repair or repeat. Rejections are zero ITT, not a fabricated native measurement. Independent-reimplementation scorer; not official author executable or a representative sample. Source family independence is not certified. The actual provider invoice is not reconciled: generation estimate $0.209829075, count contingency $0.1647638, rounded budget accounting $0.374597, remaining reserve zero.

## Persistent evidence and resumption

- Collection report reports/external_bim_edit_first3_collection_20261201.json SHA 00aedd8239e36037cce1f4966983fdf1d65dffc885229e5541a5eac43748706f
- Evaluation report reports/external_bim_edit_first3_evaluation_20261201.json SHA 0f2cf8addf07aad1fbaa67dab9bb5a1f2930b0b13054b79dd3603ebcd23137c4
- Continuation roster reports/external_bim_edit_first3_continuation_20261201.json SHA 9989f2950c36ad83181b1959439f98a966ddec64e3d69b199aa6793148aa5f62

Raw count/response bytes and original approval remain private in LOCALAPPDATA/bim-markup-bench-external-bim-edit-11-task-v1/collection.sqlite3 and approval.json/run-claimed.json. Evaluation claims, result JSON, native IFCs and two exact reviewed scripts remain in first3-evaluation-v1 under the same directory. No raw source, GT, response or generated code in Git. Preserve private files. The same root and a distinct claim/policy prevent the old 33-slot runner from reinitializing and repeating these 9 calls. Any later tranche must use only the 24 disjoint remaining slot IDs and original request/count hashes from the continuation report, cross-check the 9 settled original receipts, bind separate approval and budget, and aggregate with the immutable evaluated results. The separate already scored wall creation smoke remains outside this 11-task plan. Existing first3 approval cannot authorize the remaining 24 slots. The continuation execution adapter has not yet been implemented. Read-only audit command: python -m tools.evaluate_external_bim_edit_first3 (no flags). Do not repeat --write-collection or --evaluate. No new paid requests needed to reuse the completed results.
