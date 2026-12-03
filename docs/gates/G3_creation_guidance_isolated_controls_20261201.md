# G3 — Six-source isolated developer controls and shared native grader (2026-12-01 KST)

Issue #247 / Draft PR #250. Follow-up to 40de6d16ff80f32271183995fe27cc6e3977abac. Frozen manifest, model requests, core evaluator and historical LLM results unchanged.

## Scope

Six repository-authored synthetic wall-creation cases. Exact trusted I_NATIVE control scripts pinned before Docker execution; unknown tasks, wrong script/hash, manifest/core drift rejected before worker access. Reuse existing local image and existing inspected isolation policy without broadening the original three-source admission. Candidate mounts only the original input and its script, no network, read-only root, resource limits; candidate container removed before separate grader starts. All three arms' outputs evaluated by the identical independent native core in the same pinned Docker image and checked against host evaluation. XML compilation remains on trusted host; execution runtime is not matched. This is developer-control evidence, not model performance, formal benchmark validation or admission for arbitrary generated Python.

## Reproduction

    .\.venv\Scripts\python.exe -u -m unittest -v tests.test_creation_guidance_isolated_controls tests.test_own_crud_isolated_worker tests.test_creation_guidance_ablation
    .\.venv\Scripts\python.exe -u -m tools.creation_guidance_isolated_controls

Observed regression tests 9/9 PASS (5.353 s). Actual local Docker control run exit 0, combined remote wall time 110.864 s including tests. Six I_NATIVE candidate executions; 18 positive and 12 negative grades. All 18 positive controls PASS, all 12 negatives REJECT (six unchanged source, six unrelated building rename); all 30 isolated grades equal host grades. Original source hashes unchanged, candidate hashes and evaluator pin checked. Frozen manifest SHA256 a5c5cffc2bd4f60b47bff781f6ead373454fe84276e9a35687afa3a6db2f061e. Native core SHA256 a33c95eae894e4e8af17569fd053a7deaf8cb614c59c38bd5e9135d17e68d5a9.

Report: reports/g3_creation_guidance_isolated_controls_20261201.json, SHA256 83e7f64626ba0e5e1e59a426d38f07721406169e3c2b7a05e2e69d72a2fb3b4c. Generated using --write-report, exclusive create; normal reproduction does not overwrite the evidence. Result IFC hashes describe this run, not a claim of byte-identical reruns. The shared evaluator is a source-relative surrogate restricted to the simple wall family. No provider calls, spend or official scores. No actual generated Python execution authorization.

## Remaining gate

The 36-slot text collection requires explicit new operator consent for the proposed $0.30 estimated token cap, OWN synthetic source transfer, count/non-token costs and existing configured model/routing. No approval file created. The new developer-control pins do not authorize future model outputs. Subsequent native execution requires separately reviewed actual script/receipt/source binding; preserve failed and unresolved slots under the frozen paired-analysis plan. Do not conflate positive controls with the eventual LLM success denominator.
