# External BIM-Edit 11-task actual matched cohort, 2026-12-01 KST

Issue #247 / draft PR #250. User requested continuation after first three original tasks. No internal benchmark expansion or replay. Prior nine slots reused unchanged; 24 remaining slots collected exactly once. Residual estimate cap USD 1.50 selected within the previous proposed overall USD 2.30 scope, not a newly quoted explicit dollar amount from the user. Original first3 approval unchanged. First attempted continuation approval failed operator label length before any claim/provider call; corrected the unclaimed approval-only file before running.

## Immutable results

- Prior collection SHA 00aedd8239e36037cce1f4966983fdf1d65dffc885229e5541a5eac43748706f
- Prior evaluation SHA 0f2cf8addf07aad1fbaa67dab9bb5a1f2930b0b13054b79dd3603ebcd23137c4
- Prior continuation SHA 9989f2950c36ad83181b1959439f98a966ddec64e3d69b199aa6793148aa5f62
- Remaining24 scope SHA 4359f4713788d48293cbedb651f2785203cca5d46b82e5d83e8f965fa115e86c
- Remaining24 approval SHA 7e17f3298489c388525eb3170f20d8833182de918f64456cc360dff241a4c436
- Remaining24 collection SHA 757f321519515481346ccbdf2efe95b267605e184e0c2981e8835b777f126bab
- Remaining24 evaluation SHA 9e7440393e2b1e70a0bef1907479c1ad95255142efba30a77022fdac301eb31b
- Remaining24 original publisher GT identity SHA 2fb189a6f3b37ebb103416a50605d9810ae573c77e1b09423d3d0f6a7ed9dc58 (8/8 matches)
- Combined report SHA e25cf0d03cc3a531d062f3fab2c4516390214d31b3aea7dd7977040137c5dab9

| All 11 original tasks | D_MANAGED | I_NATIVE | D_FULL |
|---|---:|---:|---:|
| Strict pass | 2 | 1 | 0 |
| Strict fail | 9 | 6 | 11 |
| Unresolved | 0 | 4 | 0 |
| Mean ITT score bounds | 0.181818 | 0.298200–0.661836 | 0 |
| Native IFC outputs | 2 | 5 | 0 |
| Output tokens | 6662 | 10988 | 14650 |
| Total tokens | 2001794 | 2006311 | 2010529 |

Combined 3 strict pass, 26 confirmed fail, 4 unresolved; 14 submission rejects, 8 XML compiler rejects, 7 native scores, 4 unresolved isolated Python errors. The remaining 24 have one strict pass (native column delete), nineteen confirmed failures and four unresolved. None of the eight additional managed XML tasks reaches a native score. Full XML has no native output in all 11. All-attempt output token reduction managed vs native 39.37%, total reduction about 0.23%. Python's mean ITT lower bound already exceeds managed XML's mean; its strict pass interval includes both worse and better than managed. No general superiority or statistical significance established. The unresolved executions are not automatically scored zero and were not replayed. Exact worker failure diagnostic was not persisted by this evaluator (only error class and stage); isolated invocation failures cannot be attributed to model semantics vs environment without further evidence. Do not change outcomes retroactively or re-call LLMs.

33 generation and 33 count requests across tranches; 24 new each in this turn. Remaining accounted USD 0.988491, combined USD 1.363088 including count contingency 0.5986334; generation usage estimate 0.764439275. Invoice not reconciled. No additional provider calls for audit, evaluation or aggregation. Source-only masked observations, exact original frozen request hashes, independent-reimplementation score, 9 exact source hashes for 11 tasks, not certified independent families or representative of full dataset. Existing wall creation smoke remains separate. 36 original roster unchanged: 11 evaluated in this cohort, one prior smoke, 18 capacity blocked, 6 missing.

## Resumption and preservation

Private first3 SQLite/approval/evaluation files stay at LOCALAPPDATA/bim-markup-bench-external-bim-edit-11-task-v1. Remaining24 private artifacts in remaining24-v1 child; raw responses, original candidate bytes and native IFCs stay local. Reports contain only digest-bound results and usage. No new branch/worktree. The new adapter verifies prior original receipts and frozen continuation, uses disjoint remaining IDs, unique response IDs across tranches, separate exclusive claim, no replay. No GT bytes passed to provider. No generated Python outside isolated worker. No candidate repair or rescoring. Verify combined report read-only via python -m tools.analyze_external_bim_edit_11_actual --check.

Next priority is failure attribution based on frozen responses and existing compiler/worker capability, not additional model calls or a new synthetic cohort. Any diagnostic evaluation must be distinguished from the frozen first-attempt result.
