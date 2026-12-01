# External declarative-state reference v1 (prospective)
Read together with language.md. All three arms receive the same references.
Only the designated file may be edited. XML is complete document state, not
an operation list. No XML authoring APIs, feedback or automatic repair.

D_FULL: preserve native record IDs, GlobalIds, resource ownership, units and
schema. Source-bound reconstruction permits only the same attributable
inherited schema findings; never introduce or alter an inherited finding.
The host source is used for audit only, not for reconstructing omitted state.
Keep metadata-masked records and their references unchanged. No blanket waiver.

D_MANAGED: preserve root anchors and existing stable IDs/ifcGuid. New records
use fresh local IDs and omit ifcGuid. All declared coordinates are in metres
in the projected level/world frame as shown by the input. No extra attributes.
The current source-bound writer is bounded, not a general IFC editor.
- Space: id, level, x,y,z,width,depth,height. Existing ifcGuid unchanged.
- Opening: id, host, offset,sill,width,height. Door: id, opening,width,height.
  Opening/door dimensions must agree. Declare a new Opening and Door pair on
  an existing straight rectangular wall. Offset is along the wall axis from
  its start. The trusted compiler constructs the cut and simple door leaf.
- SpaceBoundary relation: space, element, kind (PHYSICAL or VIRTUAL as allowed
  by grammar). Explicitly declare the resulting projected boundary relations.
  Opaque native boundaries are checked separately by the compiler.
- Independent cuboid Space create, same-storey translation/resize and deletion
  supported only under native ownership/dependency checks. Boundary-bearing
  resize outside supported partition is rejected. Unknown/shared quantities
  and unknown dependent products are not silently changed.
- Bounded split: retain one original Space identity and declare one new Space.
  Boundary-free logical split/merge requires adjacent nonoverlapping boxes
  with exact union and no wall. Physical split requires one new straight
  full-height/full-width Wall between two cuboid spaces, one X or Y cut,
  conserved room-plus-wall volume and declared projected boundary edges.
  Source first-level rectangular physical faces are clipped and rebuilt;
  existing opening faces must not be cut. No inferred new-room metadata.
- Other edit signatures use the existing bounded managed compiler, not an
  alternative retry. Slab, column, window, door and wall support is limited by
  original native geometry and dependency contracts. No claim of universal
  CRUD coverage. No automatic fallback if a chosen writer rejects.

For every arm, only one text submission, no repair, no hidden task answers.
The same final IFC byte limit is 262144. Native execution is isolated and
requires a separately reviewed exact script. All native outputs use the same
independent IFC evaluator; source validity and engine limitations are reported
separately. This is not a normative BIXML or lossless native BIM specification.
