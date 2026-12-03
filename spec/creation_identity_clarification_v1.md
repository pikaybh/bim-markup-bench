# Creation and identity clarification — prospective v1

This note clarifies the existing runtime contracts; it does not add an operation,
change a schema, or grant access to tools. Apply the rules for the editable
representation only. All arms receive this same note.

## D_FULL: complete native graph v3
- Preserve each existing native entity's integer ID and GlobalId unless the task
  explicitly removes that entity. New entities need unused positive integer
  IDs; references use #id. New IfcRoot entities need a valid unique IFC GlobalId
  encoded as an s: string. Update the required relationships explicitly.
- A lifted field is the single authoritative declaration of its native
  attribute. Where a unique, eligible object-to-resource binding exists,
  object-level extrusionDepth replaces IfcExtrudedAreaSolid.Depth, and
  object-level localOrigin replaces the Coordinates attribute of the uniquely
  owned Cartesian point reached through that object's local placement.
  Retain the resource node and references, but omit the corresponding native
  attribute on that resource. Never declare the same bound value twice, even
  when both values agree. Do not remove the coordinates of other points, for
  example profile or solid-axis placement points.
- The existing lift eligibility rules apply to both existing and newly created
  objects. A field that is not eligible for lifting remains in its native
  resource; do not add an ineligible object-level field. For the straight
  single-swept-solid and uniquely owned local-placement pattern, follow the
  structure of the provided full.xml. Preserve the units and local frames.
- Include all required resource records and relationship membership changes.
  The runtime does not synthesize arbitrary missing native geometry for D_FULL.

## D_MANAGED: source-backed managed state
- For an existing projected element, preserve its local id and exact ifcGuid.
- For a new element, use a fresh local XML id and OMIT the ifcGuid attribute
  entirely. Do not invent, copy, or precompute a GUID, and do not supply an empty
  attribute. The runtime allocates its new IFC GlobalId deterministically.
- Use the existing level and relationship references as required by the task.
  The managed compiler derives native geometry and relationships within its
  supported scope. The full native graph's GlobalId authoring rule does not
  apply to the managed representation.

## I_NATIVE: native Python
- Follow the supplied Python notes and fixed input/output paths. Preserve
  existing IFC identities and use valid unique IFC identities for new roots.
- The two XML representation-specific rules above do not apply to Python.
