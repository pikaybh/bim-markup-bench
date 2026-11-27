# G3 — Conservative source-defect delta for standalone IFC XML (2026-11-27)

Issue #247 / Draft PR #250. Windows only. Local offline engineering controls, not a model trial or a change to the frozen 36-task/108-slot candidate.

## Rationale and policy

The preceding strict standalone reconstruction rejected both previously exposed public BIM-Edit inputs. Each original independently exhibits three IfcOwnerHistory.LastModifyingApplication schema findings: an incorrect native entity reference instead of IfcApplication. The new versioned offline source-delta entry point in the existing standalone graph module allows ONLY this inherited finding when its full fingerprint and multiplicity are unchanged. Strict import_graph / compile_standalone_graph remain unchanged in behavior.

The trusted host opens the SHA-pinned original for schema validation only. Its finding key binds the affected native entity ID, referenced entity ID/type, exact diagnostic hash, full affected record hash, referenced record hash, and direct inbound entity/attribute usages. New/altered findings, unknown finding categories, source SHA mismatch, and source/result schema mismatch fail closed. The typed XML reconstruction supplies every entity and attribute, not the original file. Reopen the staged native result, compare exact graph XML and finding multiset again, and verify the original hash before exclusive atomic commit. No model-facing waiver, automatic repair, raw diagnostic/record exposure, GT, or scorer. This policy is intentionally conservative: an otherwise legitimate edit changing a retained defective OwnerHistory's direct usages can be refused. EXPRESS WHERE rules and full geometric/task validity are not covered.

## Actual native reconstruction (no-edit)

| Original task | XML bytes | Original findings | Restored findings | New/altered | Graph and independent native parity |
| --- | ---: | ---: | ---: | ---: | --- |
| WIN-UPD-DIR-A-002 | 617888 | 3 | 3 | 0 | PASS |
| DOR-DEL-DIR-A-001 | 554088 | 3 | 3 | 0 | PASS |

Existing independent-code v0.55 source/candidate schema-message delta also passes both. Both use IfcOpenShell 0.8.4.post1 with EXPRESS rules disabled, so this is a second implementation check, not an independent validator engine. Both originals remain byte-unchanged and strictly invalid. A separate developer-authored wall Name change on the first source matches independent native edit by full entity-graph fingerprint and native parity. It is NOT a benchmark task solution.

## Regression controls

Tests in tests/test_standalone_source_delta.py verify both real reconstructions, unchanged strict rejection, clean input strict behavior, actual name edit, source SHA mismatch, clean-source vs defective-result rejection, cloned error, same-count relocated error, altered defective record, changed invalid reference target, new direct usage and unrelated new schema finding. All reject cases leave no output. No original IFC or XML data committed. Prior strict standalone tests pass.

Reproduce:

    .\.venv\Scripts\python.exe -m unittest -v tests.test_standalone_source_delta tests.test_standalone_ifc_graph

## Remaining constraints

A schema delta pass is not full validity or benchmark success. The low-level XMLs still exceed the planned 32768-byte limit by ~17–19x. Need efficient higher-level representation, genuine task editing and matched treatment semantics, independent blinded scoring, rights and missing inputs, provider/model/tokenizer and cost approval. The original strict mode remains available, the source-delta mode requires host-selected trusted source only for audit, and the live experiment remains blocked. No Mac, model, provider, new download, original GT or official score.
