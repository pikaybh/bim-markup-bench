# V2 external BIM-Edit development retest — final paired comparison

Continuation of 1de8808 (collection and XML scoring). Operator affirmatively approved the separate proposed execution of the 11 existing reviewed Python submissions. No additional provider calls, candidate edits, generation retries, or XML replay. Existing source/ground-truth pins, scorer and prior V1 reports unchanged. Same 11 development tasks, not an untouched evaluation cohort.

## Native execution evidence

All eleven complete original scripts were inspected for imports, file paths, API calls and behavior before execution. Exact reviewed script hashes bound to private execution approval SHA256 a213a525e0295e43e033ef1b54786ed76548de72a10f81c8b3bcbeb3554f7191. Unchanged pinned isolated worker (sha256:2ce0d57dff6ea443c7f5ffffd29cf8b1b50a141b77574aae5ca4646f45f3a1ee), 15-second external wall bound and common 262144-byte IFC export cap. Each candidate executed once, original IFC hash verified, artifact sealed before grader access. Private capture/claim/result and outcome hashes checked independently; container cleanup confirmed for all 11. The enclosing remote process hit its 240-second host timeout just after writing and printing both final reports; subsequent independent read-only verification found all 11 complete attempts, 33 results and matching summaries, no replay. No generated code, raw trace or IFC committed.

Classification fixed before execution: a confirmed candidate traceback with verified prestart and cleanup is a failed pipeline, as is exceeding the specified wall/capture budget; ambiguous infrastructure or export outcomes remain unresolved. V1 unresolved results are preserved, not retroactively reclassified. Actual Python: eight scored IFC outputs, two candidate AttributeError exceptions (WIN-CRE-DIR-A-001, ROM-CRE-TOP-A-002), one wall-limit failure (ROM-UPD-TOP-A-003); no unresolved. No specific attribution of wall-limit failure to algorithmic complexity.

| Arm | V1 strict confirmed / unresolved | V2 strict confirmed | V2 scored IFC | V2 mean ITT | V2 output tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| D_MANAGED | 2/11 / 0 | 2/11 | 3/11 | 0.1818181818 | 7776 |
| I_NATIVE | 1/11 / 4 | 2/11 | 8/11 | 0.5647498166 | 11276 |
| D_FULL | 0/11 / 0 | 0/11 | 1/11 | 0.0485270692 | 14286 |

All 33: 4 strict passes, 29 strict fails, no unresolved; mean ITT 0.2650316892. Managed/Python strict paired outcomes: 1 shared pass, 1 managed-only, 1 native-only, 8 shared failures. Python outperforms managed on mean ITT despite equal strict counts. Managed uses 31.0% fewer output tokens than Python; common input dominates total token usage (2022752 vs 2026443 total tokens), so do not claim comparable reduction in total cost or token count. V1 native success was bounded [1/11,5/11]; cannot establish directional improvement of native strict success. V1 native mean ITT bounded [0.2981999580,0.6618363217], also encompassing V2. Managed strict and mean unchanged; full XML has a partial score, no strict passes.

## Reproduction and next research gate

- reports/external_bim_edit_v2_actual_native_evaluation.json SHA256 a9cf1e2c0a53a0be96b8b437dd1b53f3b610aa187e4ecbcb5a44e1244d1073d8
- reports/external_bim_edit_v2_actual_comparison.json SHA256 9f8a961e5f92e7ed089c680ee58e010b2aa16b040bba5830d6266e1dd0342976
- tools/evaluate_external_bim_edit_v2_native.py: exact review gate and native/paired evaluation; execution flag is not reusable permission and the existence of final reports prevents replay. Private attempts in LOCALAPPDATA/bim-markup-bench-external-bim-edit-development-v2/v2-native-evaluation.
- Read-only regression: python -m unittest -q tests.test_external_bim_edit_v2_final tests.test_external_bim_edit_11_actual tests.test_external_bim_edit_11_failure_diagnostic. Verify hashes, paired outcomes, common roster, historical scores and failure-classification controls; no calls or execution.

Total V2 collection estimated USD 1.377, including count contingency; no invoice reconciliation. Additional API expense for native execution USD 0. No claim of official benchmark equivalence, held-out superiority, or individual causal improvement; V2 followed development on V1 outcomes and modified both arm guidance and compiler policies. Next freeze a genuinely untouched external cohort and define prospective capability coverage and fair comparison before any new paid calls. Do not continue fitting this small development roster to the desired hypothesis. One existing worktree/branch, no main merge or product changes.
