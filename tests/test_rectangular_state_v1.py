"""Compiler-quality controls on self-authored IFC; no LLM, GT or score."""
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import unittest

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.geometry
import ifcopenshell.api.spatial
from lxml import etree
import numpy as np

from src.runtime import rectangular_state_v1 as r
from tools.bibimbap_v066_ifc4_synthetic_host import fixture, guid
from tools.bibimbap_v066_ifc4_window_synthetic_host import fixture as hosted


class RectangularState(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d=Path(t.name)

    def source(self,tag,model):
        p=self.d/(tag+".ifc")
        model.write(str(p))
        h=r.digest(p)
        root=etree.fromstring(r.project_rectangular_state(p,source_sha=h))
        return p,h,root

    def compile(self,tag,p,h,root):
        d=self.d/(tag+".ifc")
        report=r.compile_rectangular_state(p,r.encode(root),d,source_sha=h)
        self.assertEqual(r.digest(p),h)
        self.assertFalse(report["model_launch_allowed"])
        return ifcopenshell.open(str(d)),report,d

    def test_noop_and_combined_crud_with_lexical_variants(self):
        for unit in ("metre","millimetre"):
            for axis in ("X","Y"):
                with self.subTest(unit=unit,axis=axis):
                    tag=unit+axis
                    p,h,doc=self.source(tag,fixture(unit=unit,axis=axis))
                    before=ifcopenshell.open(str(p))
                    self.assertEqual(len(doc[2]),2)
                    self.assertEqual(len(doc[1]),0)
                    no,report,_=self.compile(tag+"-noop",p,h,doc)
                    self.assertEqual(r._records(before),r._records(no))
                    self.assertEqual([report[k] for k in ("created","updated","deleted")],[0,0,0])
                    wall=doc[2].find(r.Q+"Solid[@kind='IfcWall']")
                    slab=doc[2].find(r.Q+"Solid[@kind='IfcSlab']")
                    old_wall=wall.get("ifcGuid")
                    old_slab=slab.get("ifcGuid")
                    wall.set("name","Renamed & rotated")
                    wall.set("x","4.25")
                    wall.set("y","2.50")
                    wall.set("yaw","37.5")
                    wall.set("height","4.2")
                    wall.set("width",".35")
                    wall.set("length","5.5")
                    doc[2].remove(slab)
                    new_ids=[]
                    for kind,xyz,angle,dims in (
                        ("IfcColumn",(8.,3.,.5),-23.,(.6,.45,3.)),
                        ("IfcSlab",(10.,1.,1.),18.,(4.,2.,.22)),
                        ("IfcWall",(3.,-4.,0.),90.,(2.,.2,2.7))):
                        g=guid(tag+"-"+kind)
                        new_ids.append(g)
                        row=r.Solid(g,kind,wall.get("storeyGuid"),kind,*xyz,angle,*dims)
                        etree.SubElement(doc[2],r.Q+"Solid",attrib=row.attrs())
                    after,rep,d=self.compile(tag+"-crud",p,h,doc)
                    self.assertEqual([rep[k] for k in ("created","updated","deleted")],[3,1,1])
                    self.assertNotIn(old_slab,{x.GlobalId for x in after.by_type("IfcRoot")})
                    self.assertEqual(after.by_guid(old_wall).Name,"Renamed & rotated")
                    # Independent native physical assertions: vertex extrema and volume.
                    settings=ifcopenshell.geom.settings()
                    settings.set(settings.USE_WORLD_COORDS,True)
                    for el in doc[2]:
                        product=after.by_guid(el.get("ifcGuid"))
                        shape=ifcopenshell.geom.create_shape(settings,product)
                        verts=np.array(shape.geometry.verts).reshape(-1,3)
                        pos=np.array([float(el.get(k)) for k in ("x","y","z")])
                        l,w,z=[float(el.get(k)) for k in ("length","width","height")]
                        ang=math.radians(float(el.get("yaw")))
                        ext=np.array([(abs(math.cos(ang))*l+abs(math.sin(ang))*w)/2,
                                      (abs(math.sin(ang))*l+abs(math.cos(ang))*w)/2,0])
                        np.testing.assert_allclose(verts.min(axis=0),pos-ext,atol=1e-6,rtol=0)
                        np.testing.assert_allclose(verts.max(axis=0),pos+ext+(0,0,z),atol=1e-6,rtol=0)
                        self.assertAlmostEqual(abs(ifcopenshell.util.shape.get_volume(shape.geometry)),l*w*z,places=6)
                        self.assertEqual(product.ContainedInStructure[0].RelatingStructure.GlobalId,el.get("storeyGuid"))
                    projected=etree.fromstring(r.project_rectangular_state(d,source_sha=r.digest(d)))
                    self.assertEqual(len(projected[2]),4)
                    self.assertEqual(len(projected[1]),0)
                    # Reorder rows, use a different numerical spelling and equivalent angle.
                    doc[2][:]=list(reversed(list(doc[2])))
                    wall.set("length","5.5000e0")
                    wall.set("yaw","397.5")
                    alt,_,_=self.compile(tag+"-lexical",p,h,doc)
                    self.assertEqual(r._records(alt),r._records(after))

    def test_storey_transfer_with_rotated_parent(self):
        model=fixture(unit="millimetre",axis="Y")
        base=model.by_type("IfcBuildingStorey")[0]
        building=model.by_type("IfcBuilding")[0]
        top=ifcopenshell.api.root.create_entity(model,ifc_class="IfcBuildingStorey",name="Upper")
        top.GlobalId=guid("new-upper-storey")
        top.Elevation=3000.
        ifcopenshell.api.aggregate.assign_object(model,products=[top],relating_object=building)
        mat=np.eye(4)
        mat[:3,:3]=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
        mat[:3,3]=[2.,1.,3.]
        ifcopenshell.api.geometry.edit_object_placement(model,product=top,matrix=mat)
        p,h,doc=self.source("storeys",model)
        wall=doc[2].find(r.Q+"Solid[@kind='IfcWall']")
        g=wall.get("ifcGuid")
        wall.set("storeyGuid",top.GlobalId)
        wall.set("z","3.25")
        after,rep,d=self.compile("transfer",p,h,doc)
        self.assertEqual(rep["updated"],1)
        e=after.by_guid(g)
        self.assertEqual(e.ContainedInStructure[0].RelatingStructure.GlobalId,top.GlobalId)
        self.assertEqual(e.ObjectPlacement.PlacementRelTo,after.by_guid(top.GlobalId).ObjectPlacement)
        projected=etree.fromstring(r.project_rectangular_state(d,source_sha=r.digest(d)))
        out=projected[2].find(r.Q+"Solid[@ifcGuid='"+g+"']")
        self.assertIsNotNone(out)
        self.assertAlmostEqual(float(out.get("z")),3.25,places=7)

    def test_opaque_hosted_geometry_preserved_and_rejection(self):
        p,h,doc=self.source("hosted",hosted(unit="metre",axis="X"))
        self.assertEqual(len(doc[2]),1)
        self.assertEqual(len(doc[1]),5)
        original=ifcopenshell.open(str(p))
        # Modify only the standalone slab while preserving the entire hosted graph.
        doc[2][0].set("height",".4")
        result,rep,_=self.compile("opaque-retained",p,h,doc)
        self.assertEqual(rep["updated"],1)
        for e in original.by_type("IfcWall")+original.by_type("IfcWindow")+original.by_type("IfcOpeningElement"):
            self.assertEqual(str(result.by_guid(e.GlobalId)),str(e))
            for x in original.traverse(e):
                self.assertEqual(str(result.by_id(x.id())),str(x))
        raw=r.project_rectangular_state(p,source_sha=h)
        def reject(tag,mutate):
            bad=etree.fromstring(raw)
            mutate(bad)
            d=self.d/(tag+".ifc")
            with self.subTest(tag=tag),self.assertRaises(r.RectangularStateError):
                r.compile_rectangular_state(p,r.encode(bad),d,source_sha=h)
            self.assertFalse(d.exists())
            self.assertEqual(r.digest(p),h)
        reject("hash",lambda x:x.set("sourceSha256","0"*64))
        reject("opaque_remove",lambda x:x[1].remove(x[1][0]))
        reject("storey_remove",lambda x:x[0].remove(x[0][0]))
        reject("bad_dim",lambda x:x[2][0].set("height","-1"))
        reject("nan",lambda x:x[2][0].set("x","NaN"))
        reject("bad_yaw",lambda x:x[2][0].set("yaw","inf"))
        reject("kind",lambda x:x[2][0].set("kind","IfcColumn"))
        reject("bad_storey",lambda x:x[2][0].set("storeyGuid",guid("missing")))
        reject("extra",lambda x:x[2][0].set("command","delete"))
        reject("duplicate",lambda x:x[2].append(etree.fromstring(etree.tostring(x[2][0]))))
        reject("opaque_collision",lambda x:etree.SubElement(x[2],r.Q+"Solid",attrib=dict(x[2][0].attrib)|{"ifcGuid":x[1][0].get("ifcGuid")}))
        reject("opcode",lambda x:etree.SubElement(x[2],r.Q+"Delete"))
        d=self.d/"bad-dtd.ifc"
        with self.assertRaises(r.RectangularStateError):
            r.compile_rectangular_state(p,b"<!DOCTYPE x [<!ENTITY z SYSTEM 'file:///x'>]><x/>",d,source_sha=h)
        self.assertFalse(d.exists())
        d.write_bytes(b"keep")
        with self.assertRaises(r.RectangularStateError):
            r.compile_rectangular_state(p,raw,d,source_sha=h)
        self.assertEqual(d.read_bytes(),b"keep")


    def test_empty_model_roundtrip_schema_matrix(self):
        import ifcopenshell.api.context
        import ifcopenshell.api.unit
        for schema in ("IFC4","IFC4X3"):
            for unit in ("metre","millimetre"):
                with self.subTest(schema=schema,unit=unit):
                    tag=schema+unit
                    f=ifcopenshell.api.project.create_file(version=schema)
                    project=ifcopenshell.api.root.create_entity(f,ifc_class="IfcProject")
                    length=ifcopenshell.api.unit.add_si_unit(
                        f,unit_type="LENGTHUNIT",
                        **({"prefix":"MILLI"} if unit=="millimetre" else {}))
                    ifcopenshell.api.unit.assign_unit(f,units=[length])
                    ctx=ifcopenshell.api.context.add_context(f,context_type="Model")
                    ifcopenshell.api.context.add_context(
                        f,context_type="Model",context_identifier="Body",target_view="MODEL_VIEW",parent=ctx)
                    site=ifcopenshell.api.root.create_entity(f,ifc_class="IfcSite")
                    building=ifcopenshell.api.root.create_entity(f,ifc_class="IfcBuilding")
                    storey=ifcopenshell.api.root.create_entity(f,ifc_class="IfcBuildingStorey")
                    for a,b in ((project,site),(site,building),(building,storey)):
                        ifcopenshell.api.aggregate.assign_object(f,products=[b],relating_object=a)
                    for i,e in enumerate(f.by_type("IfcRoot")):
                        e.GlobalId=guid(tag+"-root-"+str(i))
                    f.header.file_name.name=tag+".ifc"
                    f.header.file_name.time_stamp="2026-12-05T00:00:00"
                    p,h,doc=self.source(tag,f)
                    self.assertEqual(len(doc[2]),0)
                    for i,kind in enumerate(("IfcWall","IfcSlab","IfcColumn")):
                        row=r.Solid(guid(tag+kind),kind,storey.GlobalId,None,
                                    i*4.,1.,-.5,17.5,3.,.5,2.)
                        etree.SubElement(doc[2],r.Q+"Solid",attrib=row.attrs())
                    native,report,d=self.compile(tag+"-create",p,h,doc)
                    self.assertEqual(report["created"],3)
                    self.assertEqual(native.schema_identifier,f.schema_identifier)
                    d_sha=r.digest(d)
                    updated=etree.fromstring(r.project_rectangular_state(d,source_sha=d_sha))
                    self.assertEqual(len(updated[2]),3)
                    self.assertEqual(len(updated[1]),0)
                    # All three rectangle profiles updated in a single transaction.
                    for row in updated[2]:
                        row.set("name","Updated")
                        row.set("yaw","-63.25")
                        row.set("length","2.75")
                        row.set("width",".75")
                        row.set("height","1.25")
                        row.set("z","2.125")
                    again,rep,d2=self.compile(tag+"-update",d,d_sha,updated)
                    self.assertEqual(rep["updated"],3)
                    h2=r.digest(d2)
                    final=etree.fromstring(r.project_rectangular_state(d2,source_sha=h2))
                    self.assertEqual(len(final[2]),3)
                    for row in final[2]:
                        self.assertAlmostEqual(float(row.get("yaw")),-63.25,places=7)
                        self.assertAlmostEqual(float(row.get("length")),2.75,places=7)
                        self.assertAlmostEqual(float(row.get("width")),.75,places=7)
                        self.assertAlmostEqual(float(row.get("height")),1.25,places=7)
                        self.assertAlmostEqual(float(row.get("z")),2.125,places=7)
                    final[2][:]=[]
                    empty,rep,d3=self.compile(tag+"-delete-all",d2,h2,final)
                    self.assertEqual(rep["deleted"],3)
                    self.assertFalse(empty.by_type("IfcElement"))
                    self.assertFalse(empty.by_type("IfcRelContainedInSpatialStructure"))
                    # No orphaned geometry or changed base record remains.
                    self.assertEqual(r._records(f),r._records(empty))

    def test_shared_resources_are_opaque(self):
        f=fixture(unit="metre",axis="X")
        wall=f.by_type("IfcWall")[0]
        storey=f.by_type("IfcBuildingStorey")[0]
        duplicate=ifcopenshell.api.root.create_entity(f,ifc_class="IfcWall",name="Shared body")
        duplicate.GlobalId=guid("shared-resource")
        duplicate.Representation=wall.Representation
        duplicate.ObjectPlacement=wall.ObjectPlacement
        ifcopenshell.api.spatial.assign_container(f,products=[duplicate],relating_structure=storey)
        p,h,doc=self.source("shared",f)
        self.assertEqual(len(doc[2]),1)
        self.assertEqual({n.get("ifcGuid") for n in doc[1]},{wall.GlobalId,duplicate.GlobalId})
        self.assertTrue(all("shared" in n.get("reason") for n in doc[1]))
        out,report,_=self.compile("shared-noop",p,h,doc)
        self.assertEqual(r._records(ifcopenshell.open(str(p))),r._records(out))
        self.assertEqual(report["opaque"],2)

if __name__=="__main__":
    unittest.main()
