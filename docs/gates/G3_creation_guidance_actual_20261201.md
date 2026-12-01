# G3 — Actual 36-slot paired creation-guidance experiment (2026-12-01 KST)

Issue #247 / Draft PR #250. Frozen prospective manifest SHA256 a5c5cffc2bd4f60b47bff781f6ead373454fe84276e9a35687afa3a6db2f061e. Prior nine-slot trial unchanged. The six repository-authored synthetic wall-creation sources each received D_FULL, D_MANAGED and I_NATIVE, crossed with baseline and clarified guidance. Six paired tasks per condition; not 36 independent tasks.

## Collection and evaluation

Owner's affirmative continuation after explicit presentation of the 36-slot Luna, $0.30 token-estimate cap, OWN synthetic source transfer and no-retry scope was treated as approval. The first local record was rejected because operator description exceeded 100 characters; preserved under its original SHA256 3a9fd612942249f9a025b70eba5289f4af5fd815b799e440a59b223960902022. Only description shortened before any dispatch. Accepted approval SHA256 3cef6af9add05578f6bad2f6fd4ba039dc70232aaf180d351a760d167e37c7ea. Approved 2026-12-01T01:58:36Z, expires 2026-12-02T01:58:36Z. First six slots completed, then reopened durable ledger after remote connector interruption; all remaining slots completed normally. 36 count and 36 generation requests, no retries, no unresolved dispatch, remaining reserve zero. All receipts and source/request bindings replayed in a read-only DB transaction; unique response ID hashes confirmed. No raw responses or credentials committed.

Ten exact accepted I_NATIVE scripts reviewed against their original text and frozen source/receipt hashes, then run with the existing inspected Docker worker. All 10 passed; nine D_MANAGED and one D_FULL accepted submission compiled unchanged on the trusted host. All 20 resulting IFCs passed the same separate isolated native core and agreed with host grade. Sixteen submission rejections retained as failures. No repairs, re-prompts, additional provider requests, unresolved environment failures or official benchmark scores. Candidate execution runtime is not matched: XML host compilation versus isolated Python. The shared source-relative grader is a surrogate for this task family, not a general IFC equivalence or losslessness proof.

## Observed strict outcomes (all scheduled slots)

| Arm | Baseline | Clarified | Combined | Output tokens B/C | Total tokens B/C |
|---|---:|---:|---:|---:|---:|
| D_FULL | 0/6 | 1/6 | 1/12 | 8119/7872 | 47545/51258 |
| D_MANAGED | 4/6 | 5/6 | 9/12 | 2928/1593 | 42365/44990 |
| I_NATIVE | 6/6 | 4/6 | 10/12 | 5614/5584 | 45148/49078 |

20/36 PASS; 16/36 FAIL; 0 unresolved. All-attempt input 248674, output 31710 (includes 15489 reasoning), total 280384 tokens. D_MANAGED combined output 4521 vs I_NATIVE 11198, 59.6% fewer; total 87355 vs 94226, 7.3% fewer. Observed strict success 9/12 vs 10/12, not evidence of superiority or noninferiority. Clarified D_MANAGED output down 1335 (45.6%) but input up 3960, total up 2625 (6.2%). In each arm the shared guidance adds 660 input tokens per task. All three arms' total token usage increased with clarification.

| Arm | Both pass | Baseline only | Clarified only | Neither | Net success change |
|---|---:|---:|---:|---:|---:|
| D_FULL | 0 | 0 | 1 | 5 | +1/6 |
| D_MANAGED | 3 | 1 | 2 | 0 | +1/6 |
| I_NATIVE | 4 | 2 | 0 | 0 | -2/6 |

Observed failure diagnostics: incomplete or foreign document 8, duplicate object/resource ID 2, duplicate native/lifted value 2, invalid XML 1, invalid bounded JSON 1, invalid file identity 1, unapproved Python module import 1. All failures occurred at submission/admission, not native grading. Distinguish XML representation/transport errors from Python allowlist/file identity errors; no claim all failures are geometry failures. Root-cause diagnosis of document edits is a next separate post-hoc task, not a license to repair original scores.

Generation estimate $0.046936550; count contingency $0.0248674; rounded per-slot accounting $0.071821 against $0.30 cap; provider invoice not reconciled. Count contingency is not an observed second charge.

## Artifacts and checks

- reports/g3_creation_guidance_actual_collection_20261201.json SHA256 d36efc2a0d3781d61177ba4334d131191ded3b3f33ff87aff7bb9aa367405edf
- reports/g3_creation_guidance_actual_evaluation_20261201.json SHA256 8821570bb99a858e32d15bf3f0b60c7a2d6a724477fabfe2e6e017ab2c4e6db9
- reports/g3_creation_guidance_actual_paired_analysis_20261201.json SHA256 2811ac6ad45f54b3f14571639dccf02514eca7474db2e657ba0365f922562ef1

Actual evaluation process exit 0 (72.336 s remote wall). No repeated evaluation or collection. Offline analysis tests 4/4 PASS (0.004 s); includes missing-slot and tampered-binding negatives. Reproduce analysis without any provider/Docker calls:

    .\.venv\Scripts\python.exe -m unittest -v tests.test_creation_guidance_actual_analysis
    .\.venv\Scripts\python.exe -m tools.analyze_creation_guidance_actual

The actual evaluation tool requires the original private ledger and creates a single fresh evaluation directory; do not rerun or overwrite the completed evaluation. Result IFCs and original receipts remain local. Analysis includes per-task all-attempt token differences, paired-success-only secondary differences with exclusions, and within-guidance representation comparisons. Source family restricted, guidance changes length and content together, provider drift not fully controlled, no statistical superiority/generalization. External benchmark rights, scorer provenance and independently blind source admission remain separate unresolved gates.
