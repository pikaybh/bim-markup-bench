# Frozen V2 IFC4 compatibility audit — 2026-12-05

Issue #259; based on aa0d3b06a70db228111fbd6c88105b7e9ec4d529. Source-only
engineering controls on the four already disclosed v0.66 synthetic
IFC4 Window/Opening fixtures. Not GNI data, an independent holdout,
provider-generated candidates, or benchmark grades. No engine changes.

## Existing work reconciled

The 19 November v0.66 reports already demonstrate separate, bounded
IFC4 native D_FULL/D_MANAGED/I_NATIVE controls: 12 outputs for hosted
Door creation and 24 outputs for hosted Window move/delete, using
four metre/mm, X/Y source variants for each operation family. These
are developer-authored controls with specialized source-neutral
grammars, not the 1 December V2 whole-graph and managed-state arms.
The v0.66 D_FULL is an IFC-backed source projection, not the current
full native object graph. Do not pool the outputs, call the original
scorer compatible, or implement these old controls a second time.
The old GNI source-intake contract already implements syntactic
five-role receipt checking, with no trust anchor or launch permission.

Three historical reports, the main evidence synthesis, frozen V2 manifest
and all 15 V2 engine-file hashes were verified before the new probes.

## New executed controls, current underlying V2 routes

| Route | Input | Test | Actual outcome |
|---|---|---|---|
| Full graph export + external source delta | Four old self-authored IFC4 sources | No-op native roundtrip, full explicit record graph equal | 4/4 |
| Same full graph | Same four | Edit Wall.Name via state; independent native expected graph equal | 4/4 |
| Same full graph | Same four | Move hosted Opening by 0.25 m along wall axis; dependent Window moves with it | 4/4 |
| Same full graph | Same four | Invalid source hash / invalid lifted coordinate | 8/8 rejected; no native result committed |
| Managed-state projection | Same four | Normal source admission | 4/4 rejected: Current experimental grammar supports IFC4X3 only |
| Independent external grader | Same four | Native source admission | 4/4 rejected: Current scorer requires IFC4X3 |

The move test edits a single lifted localOrigin field, using actual
native project units and parent placement. The X-oriented sources
shift in world X; Y-oriented sources shift in world Y. Both the
Opening and dependent Window native mesh AABBs shift by the specified
0.25 m. The second window, second opening and unrelated slab retain
world bounds (three unrelated products per fixture); all explicit
entity records match the independently edited native state, both
void/fill relationship counts remain two, native schema validation
passes and all source bytes remain unchanged. This is not a general
CSG/shape equivalence or alternate valid solution test; full topology
and geometry coverage is not demonstrated. No independent V2 Python
worker execution, actual V2 request collection, or scoring is included.

Artifact SHA-256:

- ifc4_route_audit_20261205.json:
  d267f93123d1f44dc5e361ecb5b0d6147bb0e56e0cdbee3d63d17b8c530d34f1
- ifc4_full_physical_move_20261205.json:
  f606b1926b30b94f5fec43bdc5e5e1a4d322c8e4dbfe6422e42437fc9d1d0ffd

Reproduce from repository root:

    python docs/manuscript/audit_ifc4_frozen_routes.py --check
    python docs/manuscript/audit_ifc4_full_physical_move.py --check

The audits only recreate temporary self-authored fixtures. They check
frozen hashes, actual native output, source preservation, fail-closed
admission and canonical report bytes. No old candidate is executed.

## Metadata-only additional source search

Search on 5 December 2026: "IFC4X3_ADD2 architectural sample IFC model
open license different projects building download small" and two
related IFC4.3 architectural dataset searches. The curated
[BIMvoice IFC sample index](https://github.com/BIMvoice/ifcsamples)
lists multiple schemas, but direct index access failed and it cannot
establish asset-level rights or independent building provenance.
[PCERT architectural sample](https://archade.app/marketplace/bim-content/ifc-libraries/ifc4x3-pcert-building-architecture)
is advertised as IFC4X3_ADD2; related certification discipline models
share a scene, not separate independent architectural projects.
[Tafraout Salim architectural IFCs](https://zenodo.org/records/6397164)
has three individually listed files (4.3 MB, 933.4 kB, 1.5 MB);
public metadata accessed did not establish schema, rights or lineage,
and each raw input is above the previous 256 KiB output cap (not proof
of output size). No file downloaded. buildingSMART
[IFC specification examples](https://github.com/buildingSMART/IFC4.x-specification-models/blob/main/README.md)
retain stated CC BY-ND 4.0 final-IFC restriction. This bounded search
does not certify any source or prove absence of all eligible datasets.

## Decision and precise remaining work

A prospective IFC4 study can build on real existing engineering code,
not on a speculative schema conversion. Full graph already accepts
IFC4 at the underlying native route for these small fixtures. The
common matched observation builder still needs a managed projection;
therefore successful full-only compilation does not imply end-to-end
V2 readiness. The current managed projector also restricts project
units to metres after its IFC4X3 schema guard. Do not bypass either
guard or alter the frozen scorer.

Separate future protocol implementation, before any held-out IFC read:

1. Reuse the existing specialized IFC4 Door/Window final-state compilers
   as developer controls; explicitly define a common managed vocabulary
   and native-unit/world-frame policy for a new IFC4 route. Preserve
   opaque IFC records and fail closed for unsupported dependencies.
2. Specify the shared observation contract and arm-specific editable
   bases for full graph, managed state and Python. Test byte/digest
   parity for all source observations, generic one-shot text transport,
   schema/unit-preserving no-op and positive/negative native edits on
   disjoint developer fixtures. The prior specialized v0.66 controls
   are not the new end-to-end evidence.
3. Implement a separately versioned schema-aware independent evaluator,
   with target association, intent/dependencies, relative validity and
   preservation checks, including alternative legitimate native encodings.
   Keep all V2 evaluator code and scores frozen. Obtain independent
   reviewer verification before admitting new source families.
4. Reuse the existing five-role intake barrier
   (docs/protocol/bibimbap_v066_zenodo_source_steward_handoff_20261119.md).
   Independent source/task/reviewer/rights stewards plus research owner
   must provide authentic rights, provenance, source hashes and sealed
   private evaluation artifacts. The current hash-only checker cannot
   establish independent identity or signatures. GNI is not acquired;
   its 724,338,765-byte two-archive acquisition is not authorized.
5. Only after task-neutral controls and the steward barrier pass, freeze
   cohort and cluster-level sample/analysis plan, model/version, caps,
   budget and transfer terms. No current launch authorization.

The 210 main model generation attempts and 91 named exploratory attempts
are unchanged. The 12 new native developer outputs do not increase either
generation count. Existing source independence and rights gates remain
blocked. No changes to frozen engine, evaluator, previous reports, main,
or BIXML/Xim. No provider calls or external IFC acquisition.
