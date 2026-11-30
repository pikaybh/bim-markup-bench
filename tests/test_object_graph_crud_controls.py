"""Developer-authored whole-state XML CRUD controls; never model tools.

No direct IFC API mutation is used for the whole-state arm. The independent
native references are invoked separately after the XML state is authored.
The two public tasks are previously exposed controls, not held-out trials.
"""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
import uuid

from lxml import etree
import ifcopenshell
import ifcopenshell.validate

from src.runtime import standalone_ifc_graph as g
from src.runtime import standalone_object_graph as o
from src.runtime.ifc_snapshot import snapshot_source
from src.runtime.managed_projected_state import (
    project_managed_state,compile_managed_state,Q as MQ,
)
from src.evaluation.three_case_source_rubric import score_source_relative
from tests.oracles.python.independent_ifc_checker import parity_report
from tests.oracles.python.independent_ifc_oracle import manual_ifc_reference
from tests.oracles.python.independent_public_door_delete import native_door_opening_delete
from tests.test_compiler import SOURCE
from tools import verify_prompt_grounded_spatial_wall as public_wall
from tools.verify_public_door_delete_gate import verified_public_source

Q=o.Q


def encode(root):
    return etree.tostring(root,encoding="utf-8",xml_declaration=True)


def text(s):
    return "s:"+s


def arr(*values):
    return json.dumps(values,separators=(",",":"))


def ref(n):
    return "#"+n.get("id")


def by_guid(root,guid):
    return next(n for n in root.iter() if n.get("GlobalId")==text(guid))


def authored_wall(raw,guid,*,length=4.,thickness=.2,height=3.,origin=(0.,4.,0.),storey_guid=None):
    """Explicit v3 state for a straight wall along world X in metre units.

    No cloning an output IFC or native geometry call. All new representation
    and placement records are authored as XML; only existing context and
    containment references are taken from the source XML.
    """
    root=etree.fromstring(raw)
    objects,resources=root
    idx=max(int(n.get("id")) for n in (*objects,*resources))
    def add(cls,**attrs):
        nonlocal idx
        idx+=1
        return ref(etree.SubElement(resources,Q+cls,id=str(idx),**attrs))
    body=next(n for n in resources if n.tag==Q+"IfcGeometricRepresentationSubContext"
              and n.get("ContextIdentifier")=="s:Body")
    storey=next(n for n in resources if n.tag==Q+"IfcBuildingStorey"
                and (storey_guid is None or n.get("GlobalId")==text(storey_guid)))
    containment=next(n for n in resources if n.tag==Q+"IfcRelContainedInSpatialStructure"
                     and n.get("RelatingStructure")==ref(storey))
    points=add("IfcCartesianPointList2D",CoordList=arr(
        [0.,0.],[0.,thickness],[length,thickness],[length,0.],[0.,0.]))
    curve=add("IfcIndexedPolyCurve",Points=points,SelfIntersect="false")
    profile=add("IfcArbitraryClosedProfileDef",ProfileType=text("AREA"),OuterCurve=curve)
    p0=add("IfcCartesianPoint",Coordinates=arr(0.,0.,0.))
    z=add("IfcDirection",DirectionRatios=arr(0.,0.,1.))
    x=add("IfcDirection",DirectionRatios=arr(1.,0.,0.))
    solid_axis=add("IfcAxis2Placement3D",Location=p0,Axis=z,RefDirection=x)
    extrusion=add("IfcDirection",DirectionRatios=arr(0.,0.,1.))
    solid=add("IfcExtrudedAreaSolid",SweptArea=profile,Position=solid_axis,
              ExtrudedDirection=extrusion) # Depth lives on Wall.
    shape=add("IfcShapeRepresentation",ContextOfItems=ref(body),
              RepresentationIdentifier=text("Body"),RepresentationType=text("SweptSolid"),
              Items=arr(solid))
    representation=add("IfcProductDefinitionShape",Representations=arr(shape))
    loc=add("IfcCartesianPoint") # Coordinates live on Wall.
    axis=add("IfcAxis2Placement3D",Location=loc,Axis=z,RefDirection=x)
    placement=add("IfcLocalPlacement",RelativePlacement=axis)
    idx+=1
    wall=etree.SubElement(objects,Q+"Wall",id=str(idx),GlobalId=text(guid),
            Name=text("Created by declarative XML"),ObjectPlacement=placement,
            Representation=representation,extrusionDepth=repr(height),localOrigin=arr(*origin))
    containment.set("RelatedElements",arr(*json.loads(containment.get("RelatedElements")),ref(wall)))
    return encode(root),storey.get("GlobalId")[2:]


def authored_door_delete(raw,door_guid,opening_guid):
    """Developer edits explicit XML final state, including dependent records.

    Use v2 resource view for dependency bookkeeping, then re-lift the edited
    XML into v3. No native output, native mutator or managed compiler used.
    """
    root=etree.fromstring(o.expand_object_graph(raw))
    rows={int(n.get("id")):n for n in root}
    door=by_guid(root,door_guid); opening=by_guid(root,opening_guid)
    deleted={int(door.get("id")),int(opening.get("id"))}
    initial=set(deleted)
    schema=g.ifcopenshell.ifcopenshell_wrapper.schema_by_name(root.get("schema"))
    def is_root(n):
        d=schema.declaration_by_name(n.tag[len(Q):]).as_entity()
        return any(a.name()=="GlobalId" for a in d.all_attributes())
    def references(n):
        return {i for k,v in n.attrib.items() if k!="id"
                for i in o._refs(g._read_compact_value(v),[0])}
    # Explicit relationship membership changes. Never remove a surviving
    # member of a shared relation or guess at arbitrary IFC dependencies.
    for idx,n in rows.items():
        if idx in initial or not (references(n)&initial):
            continue
        cls=n.tag[len(Q):]
        if cls in ("IfcRelFillsElement","IfcRelVoidsElement","IfcRelSpaceBoundary"):
            deleted.add(idx)
        elif cls in ("IfcRelDefinesByProperties","IfcRelAssociatesMaterial",
                     "IfcRelDefinesByType","IfcRelAssociatesClassification",
                     "IfcRelContainedInSpatialStructure"):
            key="RelatedElements" if cls=="IfcRelContainedInSpatialStructure" else "RelatedObjects"
            prior=json.loads(n.get(key))
            remaining=[x for x in prior if int(x[1:]) not in initial]
            if remaining:
                n.set(key,arr(*remaining))
            else:
                deleted.add(idx)
                if cls=="IfcRelDefinesByProperties":
                    pset=int(n.get("RelatingPropertyDefinition")[1:])
                    assert rows[pset].tag==Q+"IfcPropertySet"
                    deleted.add(pset)
        else:
            raise AssertionError("Unexpected direct dependent "+cls)
    # Remove only exclusively referenced, non-root resources reachable from
    # the deleted records. Preserve shared resources and all other roots.
    outgoing={i:references(n) for i,n in rows.items()}
    reachable=set(deleted); todo=list(deleted)
    while todo:
        for j in outgoing[todo.pop()]:
            if j not in reachable and not is_root(rows[j]):
                reachable.add(j);todo.append(j)
    # Fixed-point: keep every resource referenced by any surviving record.
    while True:
        keep={j for i in rows.keys()-reachable for j in outgoing[i] if j in reachable}
        assert not keep&deleted,"Surviving record references explicitly removed root"
        if not keep:break
        reachable-=keep
    for idx in reachable:root.remove(rows[idx])
    # The compact v2 is still a fully declared XML state, not a native result.
    # Canonical export order is inherited from the original XML.
    return o.lift_object_graph(encode(root)),len(deleted),len(reachable-deleted)


class ObjectGraphCRUDControls(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)

    def test_own_wall_create_and_delete_three_representations(self):
        before=snapshot_source(SOURCE)
        new_id="new_standalone_wall"
        guid=ifcopenshell.guid.compress(uuid.uuid5(
            uuid.UUID("9218e3de-9b55-4960-b9b0-e4dddf796ebd"),
            f"bim-markup-v0.1:{before.source_sha256}:IfcWall:{new_id}").hex)
        v3=o.export_object_source(SOURCE)
        raw,storey_guid=authored_wall(v3,guid)
        a=self.folder/"full-create.ifc"
        o.compile_object_graph(raw,a)
        managed=etree.fromstring(project_managed_state(SOURCE,source_sha=before.source_sha256))
        level=managed.find(".//"+MQ+"Wall").get("level")
        etree.SubElement(managed.find(MQ+"Elements"),MQ+"Wall",id=new_id,
                          level=level,x1="0",y1="4",z1="0",x2="4",y2="4",z2="0",
                          height="3",thickness="0.2")
        b=self.folder/"managed-create.ifc"
        compile_managed_state(SOURCE,encode(managed),b,source_sha=before.source_sha256)
        c=self.folder/"native-create.ifc"
        manual_ifc_reference(SOURCE,c,"CREATE_WALL",new_guid=guid,storey_guid=storey_guid,
                             start=(0.,4.,0.),end=(4.,4.,0.),height=3.,thickness=.2)
        for candidate in (a,b):
            parity=parity_report(candidate,c)
            self.assertTrue(parity["parity"],parity)
        # Remove the independently authored object AND its new resource rows,
        # restore original containment membership from the original XML state.
        # This is an explicit final-state authoring control on the new IFC.
        created=etree.fromstring(o.export_object_source(a))
        orig=etree.fromstring(v3)
        keep={n.get("id") for section in orig for n in section}
        for section in created:
            for n in list(section):
                if n.get("id") not in keep:section.remove(n)
        relation=next(n for n in created[1] if n.tag==Q+"IfcRelContainedInSpatialStructure")
        relation.set("RelatedElements",next(n for n in orig[1]
            if n.get("id")==relation.get("id")).get("RelatedElements"))
        out=self.folder/"full-delete.ifc"
        o.compile_object_graph(encode(created),out)
        m=etree.fromstring(project_managed_state(b,source_sha=snapshot_source(b).source_sha256))
        m.find(MQ+"Elements").remove(m.find(".//"+MQ+"Wall[@ifcGuid='"+guid+"']"))
        mb=self.folder/"managed-delete.ifc"
        compile_managed_state(b,encode(m),mb,source_sha=snapshot_source(b).source_sha256)
        nc=self.folder/"native-delete.ifc"
        manual_ifc_reference(c,nc,"DELETE_WALL",target_guid=guid)
        for candidate in (out,mb,nc):
            self.assertTrue(parity_report(SOURCE,candidate)["parity"])
        self.assertEqual(snapshot_source(out).graph_fingerprint,before.graph_fingerprint)
        self.assertEqual(snapshot_source(SOURCE).source_sha256,before.source_sha256)
        print("OWN_WALL_CREATE_DELETE_3_WAY_PASS",flush=True)

    def test_original_door_mapped_geometry_delete_three_representations(self):
        public,ids,source=verified_public_source()
        before=snapshot_source(source)
        raw=o.export_object_source(source)
        authored,removed,resources=authored_door_delete(raw,ids["door"],ids["opening"])
        a=self.folder/"full-delete.ifc"
        report=o.compile_object_graph_source_delta(authored,a,trusted_source=source,
                                                   source_sha256=before.source_sha256)
        self.assertEqual(report["introduced_schema_findings"],0)
        self.assertEqual(removed,10)
        self.assertEqual(resources,24)
        # Both original doors use the SAME native representation map.
        # Explicitly prove its entire forward graph survived byte-for-byte
        # at the individual STEP record level, not just a bounding box.
        original_model=ifcopenshell.open(str(source))
        removed_door=original_model.by_guid(ids["door"])
        kept_door=next(d for d in original_model.by_type("IfcDoor") if d!=removed_door)
        def maps(door):
            return [item.MappingSource for rep in door.Representation.Representations
                    for item in rep.Items if item.is_a("IfcMappedItem")]
        shared=maps(removed_door)
        self.assertEqual(len(shared),1)
        self.assertEqual(shared,maps(kept_door))
        output=ifcopenshell.open(str(a))
        self.assertEqual([e.id() for e in maps(output.by_guid(kept_door.GlobalId))],
                         [e.id() for e in shared])
        for entity in original_model.traverse(shared[0]):
            self.assertEqual(str(output.by_id(entity.id())),str(entity))
        # A bare object deletion, leaving its dependent references behind,
        # must not be silently repaired by the standalone importer.
        invalid=etree.fromstring(raw)
        for guid in (ids["door"],ids["opening"]):
            n=by_guid(invalid,guid);n.getparent().remove(n)
        invalid_path=self.folder/"dangling-delete.ifc"
        with self.assertRaises(g.StandaloneGraphError):
            o.compile_object_graph_source_delta(encode(invalid),invalid_path,
                    trusted_source=source,source_sha256=before.source_sha256)
        self.assertFalse(invalid_path.exists())
        managed=etree.fromstring(project_managed_state(source,source_sha=before.source_sha256))
        for guid in (ids["door"],ids["opening"]):
            n=managed.find(".//*[@ifcGuid='"+guid+"']")
            n.getparent().remove(n)
        b=self.folder/"managed-delete.ifc"
        compile_managed_state(source,encode(managed),b,source_sha=before.source_sha256)
        c=self.folder/"native-delete.ifc"
        native_door_opening_delete(source,c,ids["door"],ids["opening"])
        for candidate in (a,b,c):
            verdict=score_source_relative(public["task_id"],source,candidate,public["instruction"])
            self.assertTrue(verdict["source_relative_native_checks_pass"])
            self.assertIsNone(verdict["official_bim_edit_score"])
        self.assertTrue(parity_report(a,c)["parity"])
        self.assertTrue(parity_report(b,c)["parity"])
        self.assertEqual(snapshot_source(source).source_sha256,before.source_sha256)
        print("PUBLIC_MAPPED_DOOR_DELETE_3_WAY_PASS",removed,resources,
              len(raw),len(authored),flush=True)

    def test_clean_exact_legacy_precision_and_escaped_text(self):
        # Standalone without a source file, including numbers embedded in
        # string literals that must never be interpreted as real tokens.
        m=ifcopenshell.file(schema_version=(4,3,0,0))
        m.create_entity("IfcCartesianPoint",Coordinates=(2.8000000000000003,
                        6.123031769111886e-17,-3.1249999999999867))
        label="quoted '3.14' #42 .AREA. 7E-9 \\ text"
        m.create_entity("IfcPropertySingleValue",Name=label,
                        NominalValue=m.create_entity("IfcReal",0.017453292519943278))
        m.create_entity("IfcPropertySingleValue",Name="int",
                        NominalValue=m.create_entity("IfcInteger",42))
        v1=g.export_model(m)
        raw=o.lift_object_graph(g.compact_graph_xml(v1))
        out=self.folder/"clean-legacy.ifc"
        report=o.compile_object_graph(raw,out)
        self.assertTrue(report["native_schema_validation_passed"])
        self.assertFalse(report["original_ifc_required"])
        self.assertEqual(g.export_source(out),v1)
        self.assertEqual(ifcopenshell.open(str(out)).schema_identifier,"IFC4X3")

    def test_legacy_exact_source_reconstruction_and_strict_rejection(self):
        public,source,digest=public_wall.verified_public_input()
        f=ifcopenshell.open(str(source))
        self.assertEqual(f.schema_identifier,"IFC4X3")
        logger=ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(f,logger,express_rules=False)
        self.assertEqual(Counter(x["attribute"] for x in logger.statements),{
            "IfcCurveBoundedPlane.InnerBoundaries":4,
            "IfcRelSpaceBoundary.RelatedBuildingElement":2})
        raw=o.export_object_source(source)
        out=self.folder/"restored.ifc"
        with self.assertRaises(g.StandaloneGraphError):
            o.compile_object_graph(raw,out)
        self.assertFalse(out.exists())
        report=o.compile_object_graph_source_delta(raw,out,trusted_source=source,source_sha256=digest)
        self.assertEqual(report["source_schema_findings"],6)
        self.assertEqual(report["candidate_schema_findings"],6)
        self.assertFalse(report["native_schema_validation_passed"])
        self.assertEqual(g.export_source(source),g.export_source(out))
        self.assertEqual(snapshot_source(source).graph_fingerprint,snapshot_source(out).graph_fingerprint)
        self.assertTrue(parity_report(source,out)["parity"])
        self.assertEqual(ifcopenshell.open(str(out)).schema_identifier,"IFC4X3")
        self.assertEqual(snapshot_source(source).source_sha256,digest)
        print("PUBLIC_WALL_EXACT_LEGACY_RECONSTRUCTION",len(raw),flush=True)

    def test_legacy_boundary_defect_negative_controls(self):
        public,source,digest=public_wall.verified_public_input()
        v2=g.export_compact_source(source)
        for mode in ("change_defect","change_geometry","sub_writer_precision_change","new_required_null","clone_defect","new_use"):
            with self.subTest(mode=mode):
                root=etree.fromstring(v2)
                plane=root.find(Q+"IfcCurveBoundedPlane[@id='75']")
                boundary=root.find(Q+"IfcRelSpaceBoundary[@id='100']")
                if mode=="change_defect":
                    boundary.set("Name","s:Altered")
                elif mode in ("change_geometry","sub_writer_precision_change"):
                    # Change a point in the defective plane's forward closure.
                    point=root.find(Q+"IfcCartesianPoint[@id='68']")
                    xyz=json.loads(point.get("Coordinates"))
                    if mode=="change_geometry":xyz[0]+=0.001
                    else:
                        import math
                        xyz[0]=math.nextafter(xyz[0],math.inf)
                    point.set("Coordinates",arr(*xyz))
                elif mode=="new_required_null":
                    wall=root.find(Q+"IfcWall")
                    del wall.attrib["GlobalId"]
                elif mode=="clone_defect":
                    from copy import deepcopy
                    clone=deepcopy(boundary);clone.set("id","99999")
                    clone.set("GlobalId","s:"+ifcopenshell.guid.new());root.append(clone)
                else:
                    from copy import deepcopy
                    wrapper=root.find(Q+"IfcConnectionSurfaceGeometry[@id='76']")
                    clone=deepcopy(wrapper);clone.set("id","99999");root.append(clone)
                out=self.folder/(mode+".ifc")
                with self.assertRaises(g.StandaloneGraphError):
                    g.compile_compact_graph_source_delta(encode(root),out,
                        trusted_source=source,source_sha256=digest)
                self.assertFalse(out.exists())
        self.assertEqual(snapshot_source(source).source_sha256,digest)

    def test_original_wall_create_two_joins_three_representations(self):
        public,source,digest=public_wall.verified_public_input()
        spec=public_wall.parse_public_wall_spec(public["instruction"])
        original,projection,geom=public_wall._actual_world_geometry(public,source,spec)
        start=tuple(float(x) for x in geom["start"])
        end=tuple(float(x) for x in geom["end"])
        self.assertEqual(start[1:],end[1:])
        guid=public_wall._created_guid(digest)
        raw=o.export_object_source(source)
        authored,_=authored_wall(raw,guid,length=end[0]-start[0],
             thickness=float(spec.thickness_m),height=float(spec.height_m),
             origin=start,storey_guid=geom["storey_guid"])
        full=etree.fromstring(authored)
        new=by_guid(full,guid)
        idx=max(int(n.get("id")) for section in full for n in section)
        for offset,(host,terminal) in enumerate(((spec.first_wall,"ATSTART"),
                (spec.second_wall,"ATEND")),1):
            etree.SubElement(full[1],Q+"IfcRelConnectsPathElements",
                id=str(idx+offset),GlobalId=text(public_wall._join_guid(digest,host,guid)),
                RelatingElement=ref(by_guid(full,host)),RelatedElement=ref(new),
                RelatingPriorities="[]",RelatedPriorities="[]",
                RelatingConnectionType="s:ATPATH",RelatedConnectionType=text(terminal))
        a=self.folder/"full-wall.ifc"
        report=o.compile_object_graph_source_delta(encode(full),a,
                        trusted_source=source,source_sha256=digest)
        self.assertEqual(report["source_schema_findings"],6)
        self.assertEqual(report["candidate_schema_findings"],6)
        self.assertEqual(report["introduced_schema_findings"],0)
        managed=etree.fromstring(project_managed_state(source,source_sha=digest))
        etree.SubElement(managed.find(MQ+"Elements"),MQ+"Wall",
            id=public_wall.NEW_ID,level=geom["storey_local_id"],
            x1=str(geom["start"][0]),y1=str(geom["start"][1]),z1=str(geom["start"][2]),
            x2=str(geom["end"][0]),y2=str(geom["end"][1]),z2=str(geom["end"][2]),
            height=str(spec.height_m),thickness=str(spec.thickness_m))
        mapping=dict(projection.projected_global_ids)
        for host in (spec.first_wall,spec.second_wall):
            etree.SubElement(managed.find(MQ+"Relations"),MQ+"Connects",
                {"from":mapping[host],"to":public_wall.NEW_ID})
        b=self.folder/"managed-wall.ifc"
        compile_managed_state(source,encode(managed),b,source_sha=digest)
        base=self.folder/"native-base.ifc";c=self.folder/"native-wall.ifc"
        manual_ifc_reference(source,base,"CREATE_WALL",new_guid=guid,
            storey_guid=geom["storey_guid"],start=start,end=end,
            height=float(spec.height_m),thickness=float(spec.thickness_m))
        native=ifcopenshell.open(str(base))
        for host,terminal in ((spec.first_wall,"ATSTART"),(spec.second_wall,"ATEND")):
            native.createIfcRelConnectsPathElements(
                GlobalId=public_wall._join_guid(digest,host,guid),
                RelatingElement=native.by_guid(host),RelatedElement=native.by_guid(guid),
                RelatingConnectionType="ATPATH",RelatedConnectionType=terminal,
                RelatingPriorities=(),RelatedPriorities=())
        native.write(str(c))
        for candidate in (a,b,c):
            parity=parity_report(candidate,c)
            self.assertTrue(parity["parity"],parity)
            result=score_source_relative(public["task_id"],source,candidate,public["instruction"])
            self.assertTrue(result["source_relative_native_checks_pass"])
            self.assertIsNone(result["official_bim_edit_score"])
        self.assertEqual(snapshot_source(source).source_sha256,digest)
        print("PUBLIC_WALL_CREATE_TWO_JOINS_3_WAY_PASS",len(raw),len(encode(full)),
              len(encode(managed)),flush=True)


if __name__=="__main__":
    unittest.main()
