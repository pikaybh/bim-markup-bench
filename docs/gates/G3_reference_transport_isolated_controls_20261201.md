# G3 — Twelve-source isolated developer controls and literal transport admission (2026-12-01 KST)

Issue #247 / Draft PR #250. Follow-up to 2a87764. Engineering controls for the frozen prospective reference x transport factorial manifest, not actual LLM trials. No provider calls, model-generated code execution or official benchmark scores.

## Exact admission and unchanged validation

tools/reference_transport_admission.py provides a separate prospective ExactSession with the same one-attempt/deadline semantics as the historical OneShotTextSession. The accepted receipt binds the original exact-text submission bytes, original base and actual final document; no translation to a repaired line envelope. FactorialDocument selects the line or exact transport while retaining the existing XML validation and compile_accepted path. I_NATIVE uses the same preflight for both transports, which is not execution authorization. Malformed edits, unknown/ambiguous/overlapping anchors, incorrect file/base identity and invalid XML or Python fail closed. A rejected attempt cannot be reused. No modifications to historical transport, schema, compiler, import policy, worker or native evaluator.

## Actual control evidence

Frozen manifest SHA256 ad484d3b872fe3a1ff77696fb9356a1f1b5caffac357ca805c9433d8daad368f.
Existing evaluator core SHA256 a33c95eae894e4e8af17569fd053a7deaf8cb614c59c38bd5e9135d17e68d5a9.
Pinned local image sha256:2ce0d57dff6ea443c7f5ffffd29cf8b1b50a141b77574aae5ca4646f45f3a1ee.

Each of 12 frozen source/task pairs has one trusted developer-authored final state for each of three arms. Exact reviewed native control scripts are bound to a separate 12-task allowlist, frozen case/source SHA and script SHA; arbitrary/generated Python is not admitted. The original source and editable base pins are checked. Both literal transports admit the same exact final bytes (72 submissions, 36 pairs). XML compiles directly from the exact accepted session, and trusted Python executes inside the previously inspected pinned worker; only one native output per identical final state, not two executions. The two reference bundles do not change deterministic developer control behavior; no claim of 144 independently run controls. Worker removes candidate before separate grader. Independent source-relative grading uses the same pinned core for every arm and both negative controls; all isolated grades equal host grades. Source SHA remains unchanged.

| Arm | Accepted line | Accepted exact | Native PASS |
|---|---:|---:|---:|
| D_FULL | 12/12 | 12/12 | 12/12 |
| D_MANAGED | 12/12 | 12/12 | 12/12 |
| I_NATIVE | 12/12 | 12/12 | 12/12 |

36/36 positives passed, 24/24 negatives rejected (12 unchanged and 12 collateral building rename), 72/72 transport admissions, 60/60 isolated/host grade agreement. Process exit 0, remote wall 192.688 s. Report independently inspected after completion; all source and final state pins match. No remaining containers matching the existing OWN CRUD worker name filter. Historical actual result remains 20/36 PASS, 16/36 FAIL.

Report: reports/g3_reference_transport_isolated_controls_20261201.json
SHA256 3fe6e593ee9ceb078b748c056a1eab646615c9e36abf50eb49fc1b83fb746309.

## Regression verification

    .\.venv\Scripts\python.exe -u -m unittest -v tests.test_reference_transport_admission tests.test_reference_transport_factorial tests.test_exact_text_replacement_candidate tests.test_creation_guidance_actual_analysis
    .\.venv\Scripts\python.exe -u -m tools.reference_transport_isolated_controls --write-report

22/22 tests passed (5.371 s). Includes exact original receipt binding, one-attempt rejection, invalid managed structure rejection with no output, forbidden import rejection, exact script admission negatives, all 72 transport admissions, historical frozen result and all 144 request identity checks. IfcOpenShell dependency datetime.utcnow deprecation warning only. Actual report is exclusive-write; do not overwrite it on reproduction; omit --write-report to run independent engineering controls without replacing evidence. Neither transport parity nor successful control grades predict actual LLM performance. XML trusted host compiler versus Python Docker is not matched runtime; evaluator remains a surrogate for this simple wall-creation task, not a general equivalence proof.

## Next gate

Implement separate durable offline collector and strict receipt replay selecting the frozen transport per slot, full 144-slot intercepted HTTP rehearsal, no-replay/unknown/price/tamper negatives, then separate actual collection adapter and approval gates. Current manifest reserve $1.08 / proposed cap $1.20 remains unapproved. No real model calls until independently verified model, cost, scope and explicit owner approval. Actual Python candidate execution requires separate reviewed exact receipt admission. External data rights and official scorer remain unresolved.
