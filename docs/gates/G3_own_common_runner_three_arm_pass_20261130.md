# G3 — OWN common runner actual three-arm completion (2026-11-30)

Issue #247 / Draft PR #250. Follow-up to the blocked calibration at a72e17c35b9865001ef06b4ec886f2be93469554. The historical blocked report remains unchanged. This is an actual local developer-authored synthetic control, not an LLM trial, external benchmark score or protocol registration.

## Recovery

Windows Docker Desktop was not running and its fixed Linux named pipe was absent. Started the existing installed Desktop application in the logged-in user's session using its normal executable; no reinstall, configuration edits, manual service reconfiguration, new image pull/build or alternate daemon. Existing Docker 28.3.2 Linux x86_64 responded; exact pinned image `sha256:2ce0d57dff6ea443c7f5ffffd29cf8b1b50a141b77574aae5ca4646f45f3a1ee` inspected as linux/amd64. Available memory before the actual run 2733 MiB, after verification 2324 MiB; nonpaged pool after verification 851374080 bytes. No claim that the earlier Windows memory leak is permanently resolved.

## Actual common runner

Invoked unchanged `src.runner.own_common_runner` at a72e17c using the previously measured cached reference tokenizer and a fresh temporary output folder. CLI exit 0, status PASS_ALL_THREE. I_NATIVE ran the pinned developer control in the existing OWN-only isolated worker, passed its existing independent host and isolated container graders, then passed the same separate exact native evaluator as the two XML routes. All three published fresh IFC files. The read-only worker admission object is a *pre-execution* observation (its candidate_container_created=false and worker_os_isolation_currently_verified=false fields do not describe the later successful execution).

| Arm | o200k input/output | cl100k input/output | Envelope bytes | Local elapsed seconds | Common grade |
|---|---:|---:|---:|---:|---|
| D_FULL | 11704 / 133 | 11807 / 132 | 331 | 0.922 | PASS |
| D_MANAGED | 11710 / 160 | 11814 / 158 | 341 | 1.609 | PASS |
| I_NATIVE | 11723 / 150 | 11827 / 152 | 453 | 5.891 | PASS |

All three native artifacts reopened and their byte SHA256 matched the report. Independently re-evaluated each against the source and compared all typed native records across the three outputs: exactly equal, 138 entities; IFC4X3_ADD2; only the requested North Wall swept-solid Depth 3.0 -> 3.3. Existing independent native comparator also passed both D_FULL vs I_NATIVE and D_MANAGED vs I_NATIVE (8 products, 10 relations, checked geometry/identity/relationship/property/material categories). No matching OWN candidate/grader containers remained. Original source SHA unchanged.

Source SHA: 10d57d3eeb6e50fb51493b03d7cb508d57eadeb76719afaeb71fa6658c3ecf58. Shared observation SHA: 357d8f706be9aba8b4d2e79709f92dff6664e1dff4b34d06743a2622319e6ace. Exact copied CLI report: `reports/g3_own_common_runner_three_arm_pass_20261130.json`, SHA256 daea2ed8a028074021c66fa3e532c04f4f8d481cfe2d227b923e04a53a5b3100. Native artifacts remain temporary; only aggregate report is committed. Header timestamps and elapsed times can vary.

## Reproduction and limitations

    $tp=(python -c 'import sys; print(sys.executable)')
    $out=Join-Path $env:TEMP ('own-common-'+[guid]::NewGuid())
    .\.venv\Scripts\python.exe -m src.runner.own_common_runner --tokenizer-python $tp --output-folder $out

One fixed owned task, independently authored controls, not a retrieval-driven solution or selected model. Actual provider tokens null, model calls 0, official tasks scored 0. Host XML compiler vs isolated Linux Python runtime and stricter worker timeout are not matched; elapsed seconds cannot establish a scientific performance advantage. The common native evaluator is source-relative surrogate. No claim of complete isolation against all possible arbitrary scripts or approval of external data.

Next: prospectively freeze a small OWN-only live pilot protocol including exact model snapshot, provider renderer, token usage receipts, approved spending cap, retry and failure accounting, and explicit authorization of the permitted model-generated Python path. The current three-arm runner accepts only the exact developer Python control. The frozen original 36/108 candidate, public corpus, rights/scorer and budgets remain unchanged. No paid or live model calls authorized by this evidence.
