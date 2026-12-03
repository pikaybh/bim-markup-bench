# External Python authoring reference v1 (prospective)

Use only for I_NATIVE. Native runtime: Python 3.12.16, IfcOpenShell 0.8.4.post1, NumPy 2.5.4.
Write solution.py from the supplied task and source observations. Read /input/input.ifc; write /output/result.ifc.
Preserve unrelated geometry, IFC identities and relationships. Use valid unique GlobalIds for new roots.
Match source schema and project units; geometry API dimensions and placement with is_si=True use SI metres, while direct IFC attributes use native project units.
Use the original Body context and storey. Do not assume geometry or metadata that the source does not establish.

## Verified callable API signatures (annotations omitted)

- ifcopenshell.api.aggregate.assign_object(file, products, relating_object)
- ifcopenshell.api.feature.add_feature(file, feature, element)
- ifcopenshell.api.feature.add_filling(file, opening, element)
- ifcopenshell.api.feature.remove_feature(file, feature)
- ifcopenshell.api.feature.remove_filling(file, element)
- ifcopenshell.api.geometry.add_door_representation(file, *, context, overall_height=optional, overall_width=optional, operation_type=optional, lining_properties=optional, panel_properties=optional, part_of_product=optional, unit_scale=optional)
- ifcopenshell.api.geometry.add_profile_representation(file, context, profile, depth=optional, cardinal_point=optional, clippings=optional, placement_zx_axes=optional)
- ifcopenshell.api.geometry.add_slab_representation(file, context, depth=optional, direction_sense=optional, offset=optional, x_angle=optional, clippings=optional, polyline=optional)
- ifcopenshell.api.geometry.add_wall_representation(file, context, length=optional, height=optional, direction_sense=optional, offset=optional, thickness=optional, x_angle=optional, clippings=optional, booleans=optional)
- ifcopenshell.api.geometry.add_window_representation(file, *, context, overall_height=optional, overall_width=optional, partition_type=optional, lining_properties=optional, panel_properties=optional, part_of_product=optional, unit_scale=optional)
- ifcopenshell.api.geometry.assign_representation(file, product, representation)
- ifcopenshell.api.geometry.edit_object_placement(file, product, matrix=optional, is_si=optional, should_transform_children=optional)
- ifcopenshell.api.geometry.remove_representation(file, representation, should_keep_named_profiles=optional)
- ifcopenshell.api.geometry.unassign_representation(file, product, representation)
- ifcopenshell.api.profile.add_arbitrary_profile(file, profile, name=optional)
- ifcopenshell.api.profile.add_parameterized_profile(file, ifc_class, profile_type=optional)
- ifcopenshell.api.pset.add_pset(file, product, name, ifc2x3_subclass=optional)
- ifcopenshell.api.pset.add_qto(file, product, name)
- ifcopenshell.api.pset.edit_pset(file, pset, name=optional, properties=optional, pset_template=optional, should_purge=optional)
- ifcopenshell.api.pset.edit_qto(file, qto, name=optional, properties=optional, pset_template=optional)
- ifcopenshell.api.root.create_entity(file, ifc_class=optional, predefined_type=optional, name=optional)
- ifcopenshell.api.root.remove_product(file, product)
- ifcopenshell.api.spatial.assign_container(file, products, relating_structure)

=optional denotes an installed default; it is not a literal argument. Import the corresponding API module explicitly.

## Schema and call constraints
- profile.add_parameterized_profile(f, ifc_class='IfcRectangleProfileDef') creates a profile; set XDim/YDim on the returned entity in project units. It has no profile or XDim keyword.
- Opening/void relationships use ifcopenshell.api.feature.add_feature(f, feature=opening, element=host); filling uses feature.add_filling(f, opening=opening, element=door_or_window). There is no ifcopenshell.api.void module in this worker.
- IfcSpace has Decomposes (aggregation into storey), IsDecomposedBy, ContainsElements (products in the space), BoundedBy, IsDefinedBy and IsTypedBy. It does not have ContainedInStructure in either IFC4X3 or IFC4X3_ADD2. Use aggregate.assign_object for spatial decomposition and spatial.assign_container for contained physical products.
- A change of geometry may require related opening, boundary, placement, type or quantity reconciliation. Do not silently remove or edit unrelated records.

## Execution policy
- Allowed import roots: ifcopenshell, math, numpy. No OS, sys, pathlib, arbitrary file access, shell, network, dynamic execution/import, private introspection or dynamic attribute access.
- getattr/hasattr are allowed only as direct calls with a literal attribute on the preflight allowlist. Prefer direct typed attribute access. Allowed literal names: ContainedInStructure, Coordinates, Depth, Description, FillsVoids, GlobalId, HasOpenings, Height, Items, Material, Name, ObjectPlacement, ObjectType, OverallHeight, OverallWidth, PredefinedType, RelatedBuildingElement, RelatedElements, RelatedObjects, RelatingBuildingElement, RelatingOpeningElement, RelatingStructure, Representation, Representations, Width.
- The static check is not an execution sandbox; the pinned isolated worker, review and fixed paths are mandatory. API existence is not proof of task feasibility.
- Return only a valid STEP IFC at the result path. Current worker returns at most 256 KiB (262144 bytes); wall limit 15 seconds, no retries. The future protocol must bind its exact exporter cap.

This is a version-pinned API reference, not a reference answer or an editing helper. No benchmark task ID, target geometry or output solution is supplied.
