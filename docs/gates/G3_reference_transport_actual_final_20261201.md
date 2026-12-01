# G3 final actual developmental factorial — 2026-12-01 KST

Issue #247 / Draft PR #250. **Collection, evaluation and descriptive analysis are complete for the frozen 144 slots. Stop extending this developmental experiment; next work is original external benchmark execution.**

## Frozen actual results

- Collection: `reports/g3_reference_transport_actual_collection_20261201.json`, SHA256 `c9c02a06ab870c6108e63ffa719accdd3e7500c4cf2038511181db2a60a205b3`.
- Evaluation: `reports/g3_reference_transport_actual_evaluation_20261201.json`, SHA256 `67b10f5042e938738eb0b0db13b72a4dd52d3f492db0d73be6e894fa394b85e5`.
- Paired analysis: `reports/g3_reference_transport_actual_paired_analysis_20261201.json`, SHA256 `786b1fa0de2b081a18fe6f1700ffabd4307c5d08b94be07c418a77d9b48f5e6a`.

Actual 144 generation + 144 count requests, no retry. Read-only SQLite replay revalidates the original receipts and final submission hashes. Collection permission did not include execution; later user instruction to finish the internal experiment prompted review of the 44 accepted native scripts (imports, calls, path literals, existing preflight, exact receipt hashes) and one isolated execution per accepted script. No code repair. Every accepted XML state follows the exact original transport. The existing isolated native grader and host cross-check agree for all completed grades; XML is compiled on the host, Python in the pinned isolated worker.

| Reference / transport | D_FULL | D_MANAGED | I_NATIVE |
| --- | ---: | ---: | ---: |
| legacy / line | 5/12 | 11/12 | 10/12 (1 unresolved) |
| legacy / exact | 8/12 | 11/12 | 8/12 (1 unresolved) |
| current / line | 7/12 | 12/12 | 10/12 (1 unresolved) |
| current / exact | 9/12 | 12/12 | 10/12 |
| All slots | 29/48 | 46/48 | 38/48 (3 unresolved) |

113 confirmed successes, 28 failures, 3 unresolved executions. The confirmed-success lower bound is 113/144 = 78.47%; if all unresolved ultimately passed the upper bound would be 116/144 = 80.56%. 23 submission rejections, 2 XML compiler rejections, 3 native grader rejections, and 3 isolated Python program failures without a resolved cause. Do not silently recategorize the latter, retry, or change frozen outputs.

| All-attempt tokens | D_FULL | D_MANAGED | I_NATIVE |
| --- | ---: | ---: | ---: |
| Input | 309016 | 309216 | 309920 |
| Output | 77202 | 17079 | 41862 |
| Total | 386218 | 326295 | 351782 |
| Reasoning (included in output) | 24277 | 8583 | 20165 |

Managed XML uses 59.2% fewer output tokens and 7.2% fewer total tokens than Python in this shared-observation cohort. Confirmed pass fraction is higher by 8/48 (16.67 percentage points); even all three unresolved Python outcomes passing would leave a difference of 5/48. Across the current/exact condition both arms have 12 paired samples; this is descriptive, not a confirmatory significance claim. All-attempt token comparisons are primary; both-pass-only comparisons secondary. The analysis also records paired contrasts and reference-by-transport interaction without changing sample composition or score thresholds.

Total 928152 input / 136143 output / 1064295 tokens. Usage-based generation estimate USD 0.184079700, conservative count contingency 0.0928152, rounded accounted 0.276964. Invoice not reconciled. Original approval USD 1.20 was collection only; no additional paid calls were made for evaluation.

## Reproduce without paying or re-executing candidates

```powershell
.\.venv\Scripts\python.exe -m tools.analyze_reference_transport_actual --check
.\.venv\Scripts\python.exe -m unittest -q tests.test_reference_transport_actual_final
```

The actual collection and evaluation artifacts must not be overwritten. Do not repeat --evaluate against a new path to resolve failed outcomes. The internal experiment concerns only 12 synthetic straight-wall create source families, repeated under 12 conditions, and is not an official external benchmark or broad BIM capability claim. Source XML is not the normative BIXML language.

## Transition

Stop synthetic benchmark expansion. Original external task `WAL-CRE-SPA-A-003` in the existing 36-row BIM-Edit candidate now has a real non-LLM paired feasibility run (separate report below). The original 36-row cohort is not replaced. Paid external trials and provider transfer require their own narrow authorization and an appropriate source license review. No product code, main branch or author upstream was modified.
