"""Standalone IFC XML graph engineering controls, never a model/GT trial."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.unit
from lxml import etree

from src.runtime.standalone_ifc_graph import (
    Q, StandaloneGraphError, export_source, export_model, import_graph,
    compile_standalone_graph,
)
from src.runtime.ifc_snapshot import snapshot_source
from tests.oracles.python.independent_ifc_checker import parity_report
from tests.test_compiler import SOURCE
from tools import bibimbap_v066_ifc4_window_synthetic_host as synth


def encode(doc):
    return etree.tostring(doc,encoding="utf-8",xml_declaration=True)


class StandaloneIFCGraphTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)
        self.source=SOURCE
        self.xml=export_source(self.source)

    def test_exact_complete_entity_graph_no_source_file_available(self):
        original=self.folder/"temporary-input.ifc"
        shutil.copyfile(self.source,original)
        xml=export_source(original)
        fingerprint=snapshot_source(original).graph_fingerprint
        original.unlink()
        output=self.folder/"new.ifc"
        result=compile_standalone_graph(xml,output)
        self.assertFalse(original.exists())
        self.assertFalse(result["original_ifc_required"])
        self.assertEqual(result["entity_count"],138)
        self.assertEqual(snapshot_source(output).graph_fingerprint,fingerprint)
        self.assertTrue(parity_report(self.source,output)["parity"])
        self.assertEqual(export_source(output),xml)

    def test_ifc4_metre_and_millimetre_hosted_assemblies(self):
        for unit in ("metre","millimetre"):
            with self.subTest(unit=unit):
                src=synth.write_fresh(self.folder/(unit+".ifc"),unit=unit,axis="Y")
                xml=export_source(src)
                output=self.folder/(unit+"-new.ifc")
                compile_standalone_graph(xml,output)
                self.assertEqual(snapshot_source(src).graph_fingerprint,
                                 snapshot_source(output).graph_fingerprint)
                self.assertTrue(parity_report(src,output)["parity"])
                f=ifcopenshell.open(str(output))
                self.assertEqual(len(f.by_type("IfcRelVoidsElement")),2)
                self.assertEqual(len(f.by_type("IfcRelFillsElement")),2)
                self.assertEqual(ifcopenshell.util.unit.calculate_unit_scale(f),
                                 1.0 if unit=="metre" else .001)

    def test_real_wall_height_edit_without_backing_ifc(self):
        native=ifcopenshell.open(str(self.source))
        wall=native.by_type("IfcWall")[0]
        solid=next(i for r in wall.Representation.Representations
                    for i in r.Items if i.is_a("IfcExtrudedAreaSolid"))
        self.assertEqual(solid.Depth,3.)
        doc=etree.fromstring(self.xml)
        n=doc.find(Q+"Entity[@id='"+str(solid.id())+"']")
        n.find(Q+"Attribute[@name='Depth']/"+Q+"Real").text="3.3"
        candidate=self.folder/"edited.ifc"
        compile_standalone_graph(encode(doc),candidate)
        # Independent ordinary native edit used only for the comparison.
        solid.Depth=3.3
        reference=self.folder/"manual.ifc";native.write(str(reference))
        self.assertEqual(snapshot_source(candidate).graph_fingerprint,
                         snapshot_source(reference).graph_fingerprint)
        self.assertTrue(parity_report(candidate,reference)["parity"])
        self.assertEqual(ifcopenshell.open(str(candidate)).by_id(solid.id()).Depth,3.3)

    def test_typed_property_create_update_delete_and_unicode(self):
        native=ifcopenshell.open(str(self.source))
        wall=native.by_type("IfcWall")[0]
        prop=native.create_entity("IfcPropertySingleValue",Name="Note",
                    NominalValue=native.create_entity("IfcLabel","original"))
        pset=native.create_entity("IfcPropertySet",GlobalId=ifcopenshell.guid.new(),
                    Name="Pset_StandaloneTest",HasProperties=[prop])
        native.create_entity("IfcRelDefinesByProperties",GlobalId=ifcopenshell.guid.new(),
                    RelatedObjects=[wall],RelatingPropertyDefinition=pset)
        xml=export_model(native)
        doc=etree.fromstring(xml)
        val=doc.find(Q+"Entity[@id='"+str(prop.id())+"']/"+
                     Q+"Attribute[@name='NominalValue']/"+Q+"Typed/"+Q+"Text")
        val.text="Updated <note> \uac74\uc124 & IFC"
        output=self.folder/"typed.ifc"
        compile_standalone_graph(encode(doc),output)
        result=ifcopenshell.open(str(output))
        self.assertEqual(result.by_id(prop.id()).NominalValue.wrappedValue,val.text)
        self.assertEqual(result.by_id(pset.id()).HasProperties[0].id(),prop.id())
        # Add a real declared property and add its reference to final state.
        new_id=max(e.id() for e in result)+1
        p=etree.SubElement(doc,Q+"Entity",id=str(new_id),type="IfcPropertySingleValue")
        for name,kind,text in (("Name","Text","NewProperty"),("Specification","Null",None),
                               ("NominalValue","Typed",None),("Unit","Null",None)):
            a=etree.SubElement(p,Q+"Attribute",name=name)
            v=etree.SubElement(a,Q+kind)
            if kind=="Typed":
                v.set("type","IfcInteger")
                etree.SubElement(v,Q+"Integer").text="7"
            else:v.text=text
        aggregate=doc.find(Q+"Entity[@id='"+str(pset.id())+"']/"+
                           Q+"Attribute[@name='HasProperties']/"+Q+"Aggregate")
        etree.SubElement(aggregate,Q+"Ref",id=str(new_id))
        created=self.folder/"created-property.ifc"
        compile_standalone_graph(encode(doc),created)
        f=ifcopenshell.open(str(created))
        self.assertEqual(f.by_id(new_id).NominalValue.wrappedValue,7)
        self.assertEqual(len(f.by_id(pset.id()).HasProperties),2)
        # Delete the former property and its sole reference from final state.
        doc.remove(doc.find(Q+"Entity[@id='"+str(prop.id())+"']"))
        aggregate.remove(aggregate.find(Q+"Ref[@id='"+str(prop.id())+"']"))
        deleted=self.folder/"deleted-property.ifc"
        compile_standalone_graph(encode(doc),deleted)
        f=ifcopenshell.open(str(deleted))
        self.assertEqual([p.id() for p in f.by_id(pset.id()).HasProperties],[new_id])
        self.assertNotIn(prop.id(),{e.id() for e in f})

    def test_bad_documents_fail_closed_no_result(self):
        for mode in ("unknown_schema","wrong_class","duplicate_id","missing_attr",
                     "dangling_ref","required_null","bad_real","foreign_command",
                     "type_confusion","derived_assignment"):
            with self.subTest(mode=mode):
                doc=etree.fromstring(self.xml)
                if mode=="unknown_schema":doc.set("schema","IFC2X3")
                elif mode=="wrong_class":doc[0].set("type","IfcImaginary")
                elif mode=="duplicate_id":doc[1].set("id",doc[0].get("id"))
                elif mode=="missing_attr":doc[0].remove(doc[0][0])
                elif mode=="dangling_ref":doc.find(".//"+Q+"Ref").set("id","9999999")
                elif mode=="required_null":
                    a=doc.find(".//"+Q+"Attribute[@name='GlobalId']")
                    a.remove(a[0]);etree.SubElement(a,Q+"Null")
                elif mode=="bad_real":doc.find(".//"+Q+"Real").text="NaN"
                elif mode=="foreign_command":etree.SubElement(doc,Q+"Move")
                elif mode=="type_confusion":doc.find(".//"+Q+"Real").tag=Q+"Text"
                else:
                    n=doc.find(".//"+Q+"Derived");n.tag=Q+"Null"
                dest=self.folder/(mode+".ifc")
                with self.assertRaises(StandaloneGraphError):
                    compile_standalone_graph(encode(doc),dest)
                self.assertFalse(dest.exists())

    def test_security_quotas_and_no_overwrite(self):
        for raw in (b"<!DOCTYPE a [<!ENTITY b SYSTEM 'file:///x'>]><a>&b;</a>",
                    b"x"*2000001,b"<?xml version='1.0' encoding='ISO-8859-1'?><a/>",
                    b"<?test test?>"+self.xml):
            with self.subTest(size=len(raw)),self.assertRaises(StandaloneGraphError):
                import_graph(raw)
        dest=self.folder/"existing.ifc"
        compile_standalone_graph(self.xml,dest)
        before=dest.read_bytes()
        with self.assertRaises(ValueError):
            compile_standalone_graph(self.xml,dest)
        self.assertEqual(dest.read_bytes(),before)


if __name__=="__main__":
    unittest.main()
