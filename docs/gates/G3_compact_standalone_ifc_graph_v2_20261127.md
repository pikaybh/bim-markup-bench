# G3 — Compact standalone IFC entity graph v2 (2026-11-27)

Issue #247 / Draft PR #250. Existing Windows checkout only. Offline engineering controls; no model/provider/GT/official scorer/new downloads.

## Representation

The existing `src/runtime/standalone_ifc_graph.py` now supports a second, named-attribute XML serialization of the same explicit IFC entity graph. The v1 strict and source-delta native compilation paths remain unchanged. v2 contains all explicit entity identities, class names and attribute values. It does not use opaque STEP, compression, source-specific dictionary, external file data, operations, or model-side BIM calls.

The root is `IfcGraph` in the existing experimental namespace, with version="2" and exact schema identifier. Each child is a concrete IFC class element with positive stable STEP id and IFC attribute names. Example (fragment only):

```xml
<IfcCartesianPoint id="42" Coordinates="[1.0,2.0,3.0]"/>
<IfcWall id="44" Name="s:Wall" ObjectPlacement="#40" />
```

The second line is only a grammar illustration; a valid wall also needs all required schema attributes.

- Text: literal `s:` prefix (including empty text, text resembling a reference, Unicode, whitespace, and reserved characters).
- Reference: `#` and positive integer ID. Reference targets are checked by the existing native importer.
- Boolean: `true` or `false`; integer and finite real are distinct JSON numeric types (e.g. 1 versus 1.0).
- Aggregates: bounded JSON arrays of these typed values; references/text inside arrays are quoted JSON strings. Inline IFC value: a single-key JSON object naming the exact IFC type, e.g. `{"IfcLabel":"s:Fire rating"}`, with XML attribute escaping as required.
- Omitted optional attributes expand to Null; derived attributes are determined by the installed IFC schema and must not be supplied. Missing required fields, unknown attributes/classes, duplicate IDs and invalid value types are rejected. No source file is consulted for expansion.
- Both encoded and expanded documents are subject to existing byte, entity, depth and node quotas. JSON is parsed as data, never evaluated. Exact canonical v1 export bytes must equal the expanded v2 output during compaction; native compile then checks native schema, exact typed-state reconstruction and staged IFC reopen equality.
- Source-independent strict compilation is still strict. A separate host-only source-delta wrapper delegates the existing narrowly scoped OwnerHistory policy unchanged. The original is used for defect audit, not for reconstruction.

## Measured actual size and native reconstruction

| Input | Canonical v1 bytes | Compact v2 bytes | Reduction | Native graph and independent physical parity |
| --- | ---: | ---: | ---: | --- |
| Owned IFC4X3 fixture | 37569 | 11525 | 69.3% | PASS |
| WIN-UPD-DIR-A-002 | 617888 | 266028 | 56.9% | PASS |
| DOR-DEL-DIR-A-001 | 554088 | 240252 | 56.6% | PASS |

Exact v1 inverse passed for every row. The two previously inspected original inputs retain the same 3 inherited OwnerHistory findings each; no new finding is introduced and strict compilation still rejects both. Their original bytes were not changed. No original task instruction was executed for these two reconstruction checks.

Directly editing compact XML wall extrusion Depth 3.0 -> 3.3 m on the owned fixture produces the same entity graph fingerprint and independent native result as an independently authored native edit. Typed property values, strings beginning with reserved prefixes, empty strings, Unicode, XML special characters, tabs/newlines and nested aggregates are verified by the tests. The temporary source file is removed before a separate strict v2 reconstruction. Negative controls reject missing required/unknown/derived attributes, duplicate IDs, dangling refs, NaN, incorrect value kinds, duplicate inline type keys, invalid inline type, nondeclarative nested nodes, unknown class, literal null attribute and excessive nesting.

## Reproduction

    .\.venv\Scripts\python.exe -m unittest -v tests.test_compact_standalone_graph

The five tests include all three actual measured input rows and negative subcases. Data remain in the existing local source cache; only sizes and aggregate results are recorded. No IFC/XML corpus committed.

## Scientific limits and next step

This is a lower-overhead **whole graph** representation, not a final higher-level BIXML language. Readability/usability for an LLM is a hypothesis, not measured. No provider tokenizer was used. The two original v2 documents still exceed the planned 32768-byte submission cap by 8.12x and 7.33x. Input/output token savings cannot be inferred from byte savings. The unchanged local engineering 2 MB bound does not alter the frozen trial cap or enable a trial. IFC header fidelity, broader native schema coverage, complete task correctness, and matched model execution remain unproven. Next compare bounded high-level declarative document representations and their explicit fidelity/coverage limits, without silently converting the direct arm into a command/patch generator or changing the prospective budget. Original 36/108 plan, source rights, scoring, model/provider and paid approval remain unchanged and blocked.
