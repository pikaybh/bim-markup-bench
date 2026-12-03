# External BIM-Edit first matched LLM smoke — frozen candidate and guarded transport (2026-12-01)

Issue #247 / draft PR #250. Original task `WAL-CRE-SPA-A-003` from the unchanged 36-task candidate, the same public task as the previous developer control. **No actual external model request yet.** The 144-slot OWN experiment remains closed.

## Source and rights evidence

- Task records revision `2dc6462bfab145ddf81b43e9954322855b8443dc`; IFC model revision `0ae510bd21865def4e2c6145c1244f01a1e3bcb9`.
- The exact published `simple/01_input.ifc` was fetched in a bounded read (110571 bytes) and independently compared byte-for-byte with the local file: SHA256 `e90e635629a85cf1942163db0f647a49edc6d24631ba72ec79a0381c9145a0de`.
- Publisher README SHA256 `8f0c7e5b67cd5f155f6570a713fd5f75ed8202614734e37df3566efa045460d2` declares CC BY 4.0. Source attribution: BIM-Edit benchmark authors, https://huggingface.co/datasets/BIM-Edit/BIM-Edit/tree/0ae510bd21865def4e2c6145c1244f01a1e3bcb9 ; terms https://creativecommons.org/licenses/by/4.0/ ; public task https://huggingface.co/datasets/BIM-Edit/BIM-Edit-Tasks/tree/2dc6462bfab145ddf81b43e9954322855b8443dc . The authors describe the artificial scene as a synthetic model built to isolate edits. Published license/file identity evidence is positive, but no separate rightsholder attestation for each embedded third-party component or certified anonymization.
- Local source inspection identified incidental owner/address/reference metadata. The same six entity records (IDs 1, 15, 16, 31, 233, 2014) and two STEP header records are masked in the common observation. Scan the known nontrivial person/address strings and repeated occurrences; no raw identity/address values in reports. The original source and full editable base stay immutable on the host. This is metadata minimization, not a proof of anonymity.
- The D_FULL request uses the original editable base SHA and a distinct masked view SHA. Exact old anchors must occur in the visible view and match the original uniquely; masked comments and protected-record edits are rejected. The original records are not reconstructed from the prompt or modified. All three arms have identical shared observations; only the treatment differs. The native worker, after separate exact candidate review, will read the original local IFC without feedback to the model. The entire original input and GT are never uploaded as files.

## Frozen prospective run

`configs/external_bim_edit_smoke_v1.json` SHA256 `e1263588796d227dbc9edfe1d0936f101bda97d873a1675ce2c55e03d23a8994`. This is one already developer-exposed external task, not a blind or representative 36/324-task sample, and not an official paper score. The 36-task roster stays unchanged. Freeze D_MANAGED, I_NATIVE, D_FULL order; current reference bundle, exact-string one-shot transport, GPT-6 Luna low reasoning, no tools, no retries, no feedback or truncation, shared source views. No hidden targets or reference answers in requests. Local cl100k/o200k reference counts 136957–137384 (not provider counts). Cap per arm 160000 input / 6000 output incl reasoning. The original OWN 20k cap cannot fit this external task. No long-context surcharge expected under the cap (<272000 input). Official model and price documentation checked 2026-12-01: https://developers.openai.com/api/docs/models/gpt-6-luna . Input $0.10/M, output $0.50/M, 30m cache write $0.125/M, cached read $0.01/M. Reserve $0.039 per slot including $0.10/M count contingency; total $0.117, proposed estimate ceiling $0.15. Count endpoint billing and any non-token charges are not invoice-reconciled. The existing OWN approval is invalid here.

## Execution and tests

`tools/external_bim_edit_smoke.py` builds exact source-only requests and verifies frozen manifest. `tools/external_bim_edit_live.py` adapts the existing durable ledger and guarded actual SDK transport to this one-task scope. Requires a new exact operator-approved private file and SHA, 24h maximum validity, same configured route, explicit public-license/masked-data transfer and cost review; no candidate execution. Only the fixed private LOCALAPPDATA run directory is allowed, exclusive run claim prevents second start, DB reopens without creation. Price and count gates check actual provider receipt, unknown usage and timeout halt with full reserve, no retry. SDK versions confirmed by local preflight, real credential values never printed. Default CLI makes no provider call; live collection only with new approval hash. No source/GT/raw requests or raw model responses committed.

Verified 6/6 tests with the actual SDK HTTP calls intercepted (3 simulated count + 3 simulated response calls; all 3 fixture submissions admitted, not model results; hypothetical $0.093900 accounting). Wrong or missing approval, withheld-anchor edits, over-cap counts, timeouts, unknown cache rates and replay tested. No candidate execution. No external API calls, charges or new official scores.

Reproduce without spending:
```powershell
.\.venv\Scripts\python.exe -m tools.external_bim_edit_smoke --check
.\.venv\Scripts\python.exe -m tools.external_bim_edit_live
.\.venv\Scripts\python.exe -m unittest -q tests.test_external_bim_edit_live
```

After explicit external-only collection approval, collect the three original-task responses, independently review exact generated native script and source/metadata integrity, then evaluate the immutable outputs with the same existing independent IFC scorer, under separate execution admission. Retain rejected outputs and unresolved executions. Do not compare independent scores as numerically equivalent to BIM-Edit's unpublished official evaluator. No more OWN benchmark expansion.
