# Current Python authoring reference — OWN prospective v2

Use this only for I_NATIVE. Write Python/IfcOpenShell source in solution.py,
initially empty. Read /input/input.ifc and write /output/result.ifc; the
input is immutable and the worker is isolated. Preserve existing IFC
identities, unrelated geometry and relationships. New IfcRoot identities
must be valid and unique. Use the supplied source and task, not a reference
answer. IfcOpenShell provides native entity selection, root creation,
geometry representation and placement, and spatial containment APIs.
For wall creation, use an existing Body context and the specified storey,
with correct units and placement.

Allowed import roots are exactly ifcopenshell, math, numpy. Do not import
os, sys, pathlib, or other modules. No shell, external network, arbitrary
file access, dynamic execution, dynamic import, or private Python
introspection. The preflight and isolated worker remain unchanged; use
only the authorized input/output paths. A permitted import is not a
guarantee that every API call is supported.
