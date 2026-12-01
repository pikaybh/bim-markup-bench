# Current editable-state reference — OWN prospective v2

Use only the representation named in the treatment. The supplied editable
document, not an earlier toy Building example, defines the actual grammar.
This note covers the current straight-wall experimental scope, not a general
IFC editor or normative BIXML specification.

## D_FULL — IfcGraph v3

Retain the original root namespace, version and schema. The two required
sections, in order, are Objects and Resources. Both contain flat leaf
records with attributes; no additional sections, text, comments, or nested
records. Use Wall (not IfcWall) in Objects; the other supported object
aliases are Slab, Column, Opening, Window, Door and Space. All other native
records belong in Resources. Preserve existing integer IDs, GlobalIds and
native records except for the requested changes. New IDs are unused
positive integers unique across both sections. Native references use #id,
literal strings use s:, arrays are JSON (with XML attribute escaping),
and optional null attributes are omitted. New IfcRoot records need valid
unique IFC GlobalIds. Retain necessary resource and relationship records;
the compiler does not invent missing arbitrary geometry.

For eligible exclusively owned vertical single swept-solid geometry,
extrusionDepth on the object replaces Depth on its solid. For the eligible
uniquely owned local placement point, localOrigin on the object replaces
Coordinates on that point. The lifted field is mandatory when eligible;
omit its corresponding native attribute, even if values would agree.
Retain the resource node and all references. Other points and ineligible
bindings retain their native attributes. These are native-unit local-frame
values, not automatically world dimensions. Follow the supplied graph's
existing eligible structure. Do not create an operation list.

## D_MANAGED — ManagedState 0.1-managed-candidate

Retain the original namespace, version, sourceModelSha256 and
sourceProjectionSha256. The required sections are exactly Elements and
Relations, in that order, including empty sections. Do NOT add Levels,
Level, Building, or a new root. Level records are immutable source context
restored by the trusted host. Use an existing projected level reference
from the supplied document; levels cannot be created or edited here.
Each section contains flat declarative leaf records, no extra attributes
on the sections, nested elements, comments or non-whitespace text.

Within the present wall scope, Wall has id, level, x1,y1,z1,x2,y2,z2,
height, thickness; existing walls also have ifcGuid. Coordinates are in
the level frame and dimensions in metres. Preserve existing stable ids
and ifcGuid values. New walls use a fresh unique local id and omit
ifcGuid entirely: the trusted runtime allocates it. Do not supply Name
or native IFC graph fields to managed Wall. The managed compiler derives
supported native geometry and relations, preserving opaque source assets.
Other supported managed types remain governed by the existing parser and
compiler; this reference does not add capabilities. A new node declares
state, absence of an existing managed node denotes deletion, and a changed
record denotes updated state. Do not submit procedural XML commands.

The source documents are immutable observations. Only the designated
editable file can be changed. Neither XML arm may invoke IFC APIs.
