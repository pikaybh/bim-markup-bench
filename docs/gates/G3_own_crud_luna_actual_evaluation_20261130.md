# G3 — Actual nine-slot OWN CRUD Luna native evaluation (2026-12-01 KST)

Issue #247 / Draft PR #250. Evaluated the exact nine previously collected responses after owner requested the next step. No new API call, repairs, retries or changed task/scoring rules. Collection report SHA256 7d449c6e80999d02fe60bbeab330a6eef7d2a003d3857664735f3ea3ea1879bc. Frozen collection manifest and cohort unchanged.

## Results (intention-to-treat)

| Task | D_FULL | D_MANAGED | I_NATIVE |
|---|---|---|---|
| Create | Submission rejected | Compiler rejected | PASS |
| Update | PASS | PASS | PASS |
| Delete | PASS | PASS | PASS |
| Total | 2/3 | 2/3 | 3/3 |

7/9 successful native grades. D_FULL create rejected before compilation with Duplicate native/lifted value. D_MANAGED create passed text admission but failed binding in compilation: New XML object cannot self-assign an existing or arbitrary IFC GlobalId. The runner records this as EXECUTION_OR_ENVIRONMENT_FAILED with CompilerError; specifically this is a compiler binding rejection, not evidence of an environmental outage. No IFC from either failed slot. No validation relaxation or repair. I_NATIVE create 69 native records, all existing records preserved except required containment membership. Update and delete outputs of all three arms reopen, independently grade PASS, and contain exactly equal 52 normalized typed native records for each task. Rechecked all seven IFC hashes and native grades without rerunning candidate code. All original sources unchanged.

| Arm | Input tokens | Output tokens | Total | ITT passes |
|---|---:|---:|---:|---:|
| D_FULL | 20669 | 2088 | 22757 | 2/3 |
| D_MANAGED | 20662 | 944 | 21606 | 2/3 |
| I_NATIVE | 20711 | 1972 | 22683 | 3/3 |

D_MANAGED output token reduction 52.1% vs I_NATIVE across all attempts, but with lower success. On the two jointly successful update/delete tasks D_FULL uses 725 and D_MANAGED 468 output tokens vs I_NATIVE 1158; descriptive reductions 37.4% and 59.6% respectively. Do not omit creation failures or interpret paired-success conditional counts as ITT. D_FULL overall used more output tokens than native. Single task per operation, tiny wall-only sample; no statistical superiority, no general BIM accuracy conclusion. The earlier height-only OWN smoke task remains separate.

## Execution and custody

tools/evaluate_own_crud_luna_actual.py verifies the exact collection report, read-only ledger raw response/count hashes, frozen task/source/request pins, usage and exact reconstructed final text before an exclusive evaluation directory and per-slot durable claims. Three reviewed model-produced scripts, all only editing the intended IFC using IfcOpenShell (NumPy for placement in create), exact task-bound SHA256 values: C 5236ebf423dfa81a02b61ff6e8f3ac0b6730535b20d9f31676cdcca04eeb29b1, U 5faf3bc9b60ecf38df628dab18596df8502e638c1c73e2b55fcb982f8514ede6, D 7722f8cdc0d1b7011b686baddd7ea2cd374c8996715c1f6ae8fd4564d0c0f9c4. Existing trusted control entrypoint remains unchanged in scope; separate exact actual hash admission. Same prestart-inspected pinned Docker worker and independent grader container, candidate removed before grading, no host candidate execution, no general arbitrary script authorization. Same independent native grader algorithm rechecked on host after isolated PASS. Runtime environments and grading procedures are not matched. Local elapsed seconds C native 12.094, C managed rejection .078; U full 1.360, managed 1.344, native 5.734; D full 1.204, managed 1.234, native 5.406; not causal speed comparison.

Exact summary reports/g3_own_crud_luna_actual_evaluation_20261130.json SHA256 b4cebac6a35613d5c6ab4e59e3904bfc6543588356f622b833dbb237fda8a6eb. Raw response text and IFCs remain private. Compile checks passed; all three altered script hashes rejected before execution; 11/11 existing targeted tests PASS (22.513s); no residual matching CRUD containers. No additional spend; previous generation estimate $0.010256575 (invoice not reconciled). No original benchmark scores. Original frozen 36/108 plan unchanged.

## Next

Diagnose the two create failures against the frozen public language contract, specifically redundant native/lifted fields and GUID allocation instructions. Preserve original failed results; any prospective language/prompt intervention must be versioned and tested on a new cohort, not a retroactive repair. Prioritize representative creation/relationship and additional object types, and independently resolve original benchmark rights/scorer gates. No additional inference under consumed approval.
