# G3 — Prospective one-shot document-edit transport (2026-11-30)

Issue #247 / Draft PR #250. Offline developer calibration, not preregistration or a live run. Does not modify the frozen 36-task/108-slot candidate, budget configuration, existing language spec, scoring, or source-rights ledger.

## Candidate transport v1 (proposed, not approved)

Both declarative arms receive a complete editable XML document (one leaf record per line, LF UTF-8), exact byte SHA-256, and zero-based line indexing. This is literal file text, never a BIM command interface. D_FULL is the standalone v3 complete native state; D_MANAGED is the existing source-backed managed projection. The full baseline is not inferred from a target. No task-specific context selection. The Python arm starts from empty solution.py and uses the same submission transport, but has only syntax preflight in this slice.

One serialized JSON submission with exactly filename, base_sha256, edits; each edit has start, end, text. Example illustrative wire shape (hash abbreviated here, actual required 64 lowercase hex characters):

    {"filename":"building.xml","base_sha256":"<64 hex characters>","edits":[{"start":10,"end":11,"text":"  <Wall .../>\n"}]}

Spans refer to the SAME immutable baseline, half-open [start,end), ordered nonoverlapping, no repeated start. Empty replacement deletes lines; equal endpoints insert literal text. A whole replacement is also possible with one span. No XPath, BIM API, command DSL, interpreter, geometry helpers or native mutation available to the author. The host never repairs invalid final-state XML or infers missing authored values.

The actual received UTF-8 envelope bytes (including JSON escapes, whitespace, hash, filename, offsets and every replacement) are counted once, identically for all three arms. Cap 32768; one attempt including rejected submissions; zero feedback; host-side staged result before deadline and no overwrite. Bounds 512 hunks, 100000 LF lines, 2000000 bytes document; these transport bounds are prospective, not an alteration to the old frozen schedule. Managed runtime retains its existing 32768-byte canonical final-state cap. Strict UTF-8/JSON keys/types, duplicate keys, nonfinite values, stale bases, filename/path misuse, overlap, unchanged/empty documents, invalid XML and root anchor changes fail closed. Actual final state is compiled by existing native gates, with original source hash rechecked. The full document's existing legacy schema/defect audit is host-only. The canonicalizer strips only whitespace between known leaf records, never attribute values. A temporary native artifact is discarded if the deadline expires or the source changes before publication. The 180s deadline here starts after host baseline preparation, includes submission/validation and direct compilation admission; it is not a killable worker or end-to-end model/evaluator timing proof.

## Actual offline transport replay

Developer-side line diff from already independently authored final XML in existing public-case tests (never exposed as a model tool, solution or observation). Replay EXACT final document, compile actual IFCs, then run unchanged native comparator + existing source-relative surrogate against the independent manual Python control.

| Case | Arm | Initial editable bytes | Final editable bytes | Entire submitted envelope bytes | Hunks |
|---|---|---:|---:|---:|---:|
| WIN-UPD-DIR-A-002 | D_FULL | 280200 | 280200 | 438 | 1 |
| WIN-UPD-DIR-A-002 | D_MANAGED | 4376 | 4376 | 318 | 1 |
| DOR-DEL-DIR-A-001 | D_FULL | 253475 | 249339 | 1214 | 10 |
| DOR-DEL-DIR-A-001 | D_MANAGED | 3071 | 2789 | 181 | 2 |
| WAL-CRE-SPA-A-003 | D_FULL | 200310 | 202158 | 2473 | 3 |
| WAL-CRE-SPA-A-003 | D_MANAGED | 2574 | 2917 | 556 | 2 |

All six XML submissions fit the same byte cap and reproduce the existing final-state/native results. Pretty layout increases displayed byte count relative to compact canonical XML. Native Python common envelope smoke test = 269 bytes and existing AST preflight PASS, execution_authorized false; NOT an actual comparable model-generated Python run. The prior independent native controls are still trusted developer references. Tests also cover hand-authored synthetic literal line edits, equal cap at 32768 bytes for all three arms and 32769 rejection, multibyte UTF-8, negative submissions, one attempt consumption, deadline and exclusive native output. No raw source/GT data or generated answers committed.

## Remaining scientific/operational blockers

Output transport feasibility is verified, not token or information parity. Full initial documents 200–280 KB remain large. No exact model tokenizer, model ID, provider receipts, input token accounting, output token accounting, matched source read access for I_NATIVE, actual end-to-end common runner, killable worker or live tool-call parity. The old 20000 input / 6000 output token ceilings and 180s per-arm task budget are not certified by bytes. Do not silently truncate the full documents, give target-specific hints, or raise limits. Need prospective source-only observation/access policy with measured total token accounting and same source/constraints, common executor and evaluator integration. The existing official scorer/rights/missing inputs/billing gates remain. All six XML outputs are developer replay controls, not fresh independent model trials or official task scores.

Reproduce:

    .\.venv\Scripts\python.exe -m unittest -v tests.test_one_shot_text_transport
