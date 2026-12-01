# P2/P3 prospective native API reference and execution diagnostics — 2026-12-01

Issue #247 / draft PR #250. Continuation of f020f89. Source-free runtime inspection and trusted synthetic controls only. No external model response execution, no external task target reads, no paid calls, no historical score or prompt changes.

## P2 installed API reference

The exact already-local worker image sha256:2ce0d57dff6ea443c7f5ffffd29cf8b1b50a141b77574aae5ca4646f45f3a1ee was inspected with its existing read-only, non-root, network-none container controls. A trusted probe (only /probe mounted, no source, candidate or GT) checked Python 3.12.16, IfcOpenShell 0.8.4.post1, NumPy 2.5.4. 23 callable signatures present, void.add_opening absent. Source-free native micro-controls verified parameterized rectangle dimensions, Space aggregation and feature/filling relationship creation. Both IFC4X3 and IFC4X3_ADD2 Space schema attributes inspected. No external task answers or task geometry in the guide.

- reports/external_python_api_v1_20261201.json SHA256 1827c1c899c4b978eb939abca39d0221c8122cdd1f631353229cd709e2dc09c7.
- spec/external_python_authoring_reference_v1.md SHA256 16b22e79a1056f57b03f07804dd340033b09f8fdb406e0aae5810d6b10556318.
- tools/probe_external_python_api.py produces the versioned inventory and deterministic reference; exclusive writes. The inventory pins the probe SHA and image ID.

The new reference states actual keyword names, correct module names, direct typed attribute policy and path/units/limit constraints. API presence is not proof of general editing capability. The guide is prospective, not yet inserted into any paid request. Freeze matched per-arm reference content and account for actual token budgets before another comparison. Since the reference was developed after observing failures, new outcomes must remain distinct from the original 33 first-attempt results; do not claim held-out generalization on the same tasks.

## P3 diagnostic capture

An opt-in diagnostic sink in the existing bounded attach reader preserves the raw already-capped stdout/stderr bytes, return code and capture failure flags, even on timeout/overrun. Existing callers without a sink retain their default behavior. The existing isolated runner emits opt-in lifecycle events. No relaxation of the image, mounts, user, network, kernel policy, time/memory or output constraints. No new tool exposed to an LLM.

src/runner/external_worker_diagnostics.py supplies the prospective trusted host recorder. Caller must independently review and authorize the script; a SHA match alone does not grant authority. Source and script bytes pinned, static policy checked, fresh private attempt directory claimed exclusively before staging. Bound raw capture files, capture metadata and controller error evidence written exclusively with flush/fsync. Result IFC recovered only after cleanup confirmed, existing parser/cap satisfied, and source/script checked; native grade remains a separate operation. No raw stdout/stderr, IFC or generated script committed. Caller is responsible for selecting access-controlled private storage; the wrapper does not configure OS ACLs. Interrupted attempt with only claim/capture is unresolved, never blindly replayed. Public status is not a model-failure score. Candidate stderr is untrusted, hence exporter-cap status is explicitly a report of text evidence, not an independently proven attribution.

Actual synthetic native worker controls:
- Valid IFC output: NATIVE_OUTPUT_RECOVERED, exit 0.
- Deliberate Python TypeError: ISOLATED_NONZERO_EXIT, exit 1, original stderr hash and bytes verified.
- Missing result: RESULT_EXPORT_REJECTED, exit 0.
- Wall-time timeout: WORKER_TIMEOUT, bounded prior stdout preserved.
- Output cap overrun: WORKER_CAPTURE_FAILED, bounded capture preserved.
- Preflight/replay rejected; mocked classifier checks distinguish prestart, cleanup and export-cap evidence. All original source/report pins verified unchanged.

Final regression: 33/33 pass, no skips (63.066s). Initially 26 pass / 5 skip because legacy real-Docker tests require explicit pin; reran with the same already-verified image in process-local environment. Reproduce on approved worker host with BIM_BENCH_IFC_WORKER_IMAGE_SHA set to exact image above:
python -m unittest -v tests.test_external_native_diagnostics tests.security.test_generated_candidate tests.security.test_local_docker_transport tests.test_own_crud_isolated_worker tests.test_external_bim_edit_11_actual

## Remaining gates

The historical 256 KiB return cap remains unchanged. All 11 original inputs are below it (118800–195305 bytes); output sizes can still exceed it after editing, so this is not proof of adequate export capacity. New attempt claim records original size and warning; future protocol must freeze a matched output/resource policy and explicitly classify cap failures. Larger export support requires separately reviewed bounded transport and native worker pin. No reason to weaken current security just to improve scores. P3 diagnostic gate passes; enlarged-cap engineering deferred. P4 next: source-only prospective capability/coverage manifest; connect P0/P1 compilers, P2 references and P3 recorder in a new frozen protocol, validate no-op/negative tests and matched evaluator parity before seeking new paid authority. Keep old 33 slots and 12th separate smoke immutable. No new branch/worktree, no main merge or product edits.
