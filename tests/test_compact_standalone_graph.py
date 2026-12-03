"""Compact whole IFC graph v2 calibration; never a model or official score."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest

import ifcopenshell
from lxml import etree

from src.runtime.standalone_ifc_graph import (
    Q, StandaloneGraphError, export_source, export_model,
    compact_graph_xml, expand_compact_graph_xml, export_compact_source,
    compile_compact_graph, compile_compact_graph_source_delta,
)
from src.runtime.ifc_snapshot import snapshot_source
from tests.oracles.python.independent_ifc_checker import parity_report
from tests.test_compiler import SOURCE
from tools.verify_prompt_grounded_window_pair import verified_public_task_and_source
from tools.verify_public_door_delete_gate import verified_public_source


def encode(doc):
    return etree.tostring(doc,encoding="utf-8",xml_declaration=True)


class CompactStandaloneGraphTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)
        self.v1=export_source(SOURCE)
        self.v2=compact_graph_xml(self.v1)

    def test_exact_inverse_and_source_independent_compilation(self):
        original=self.folder/"input.ifc"
        shutil.copyfile(SOURCE,original)
        compact=export_compact_source(original)
        baseline=snapshot_source(original)
        original.unlink()
        self.assertEqual(compact,self.v2)
        self.assertEqual(len(self.v1),37569)
        self.assertEqual(len(compact),11525)
        self.assertEqual(expand_compact_graph_xml(compact),self.v1)
        out=self.folder/"new.ifc"
        result=compile_compact_graph(compact,out)
        self.assertFalse(result["original_ifc_required"])
        self.assertFalse(original.exists())
        self.assertEqual(snapshot_source(out).graph_fingerprint,
                         baseline.graph_fingerprint)
        self.assertTrue(parity_report(SOURCE,out)["parity"])

    def test_direct_compact_geometry_edit_matches_independent_native_edit(self):
        original=ifcopenshell.open(str(SOURCE))
        wall=original.by_type("IfcWall")[0]
        solid=next(i for r in wall.Representation.Representations
                   for i in r.Items if i.is_a("IfcExtrudedAreaSolid"))
        root=etree.fromstring(self.v2)
        entity=root.find(Q+"IfcExtrudedAreaSolid[@id='"+str(solid.id())+"']")
        self.assertEqual(entity.get("Depth"),"3.0")
        entity.set("Depth","3.3")
        out=self.folder/"direct.ifc"
        compile_compact_graph(encode(root),out)
        solid.Depth=3.3
        manual=self.folder/"manual.ifc"
        original.write(str(manual))
        self.assertEqual(snapshot_source(out).graph_fingerprint,
                         snapshot_source(manual).graph_fingerprint)
        self.assertTrue(parity_report(out,manual)["parity"])

    def test_typed_text_aggregates_null_derived_and_reserved_string_prefixes(self):
        native=ifcopenshell.open(str(SOURCE))
        wall=native.by_type("IfcWall")[0]
        values=("#42","s:literal","true","null","",
                "line one\nline two\t<&\" \uac74\uc124")
        props=[native.create_entity("IfcPropertySingleValue",Name="P"+str(i),
                 NominalValue=native.create_entity("IfcLabel",v))
               for i,v in enumerate(values)]
        pset=native.create_entity("IfcPropertySet",GlobalId=ifcopenshell.guid.new(),
                                  Name="Pset_Compact",HasProperties=props)
        native.create_entity("IfcRelDefinesByProperties",
                             GlobalId=ifcopenshell.guid.new(),
                             RelatedObjects=[wall],RelatingPropertyDefinition=pset)
        v1=export_model(native)
        v2=compact_graph_xml(v1)
        self.assertEqual(expand_compact_graph_xml(v2),v1)
        root=etree.fromstring(v2)
        self.assertEqual(len(root.findall(Q+"IfcPropertySingleValue")),len(values))
        self.assertNotIn("Dimensions",root.find(Q+"IfcSIUnit").attrib)
        # Change typed value directly, without constructing a v1 document.
        root.find(Q+"IfcPropertySingleValue[@id='"+str(props[0].id())+"']").set(
            "NominalValue",'{"IfcLabel":"s:edited #42"}')
        out=self.folder/"values.ifc"
        compile_compact_graph(encode(root),out)
        observed=ifcopenshell.open(str(out))
        self.assertEqual([observed.by_id(p.id()).NominalValue.wrappedValue
                          for p in props],["edited #42",*values[1:]])

    def test_reject_non_declarative_or_invalid_typed_fields(self):
        for mode in ("missing_required","unknown_attr","derived_attr",
                     "duplicate_id","dangling","nonfinite","wrong_kind",
                     "duplicate_typed_key","invalid_inline_type","extra_child",
                     "unknown_class","null_literal","deep_aggregate"):
            with self.subTest(mode=mode):
                root=etree.fromstring(self.v2)
                point=root.find(Q+"IfcCartesianPoint")
                if mode=="missing_required":del point.attrib["Coordinates"]
                elif mode=="unknown_attr":point.set("Unknown","s:x")
                elif mode=="derived_attr":root.find(Q+"IfcSIUnit").set("Dimensions","#1")
                elif mode=="duplicate_id":root[1].set("id",root[0].get("id"))
                elif mode=="dangling":root.find(Q+"IfcWall").set("ObjectPlacement","#9999999")
                elif mode=="nonfinite":point.set("Coordinates","[NaN,2.0,3.0]")
                elif mode=="wrong_kind":point.set("Coordinates","s:not coordinates")
                elif mode=="duplicate_typed_key":
                    point.set("Coordinates",'{"IfcReal":1.0,"IfcReal":2.0}')
                elif mode=="invalid_inline_type":
                    point.set("Coordinates",'{"IfcWall":"s:x"}')
                elif mode=="extra_child":etree.SubElement(point,Q+"Move")
                elif mode=="unknown_class":point.tag=Q+"IfcUnknown"
                elif mode=="null_literal":point.set("Coordinates","null")
                else:point.set("Coordinates","["*30+"1.0"+"]"*30)
                out=self.folder/(mode+".ifc")
                with self.assertRaises(StandaloneGraphError):
                    compile_compact_graph(encode(root),out)
                self.assertFalse(out.exists())

    def test_previously_exposed_originals_measure_and_reconstruct(self):
        cases=(("WIN-UPD-DIR-A-002",verified_public_task_and_source()[1],617888,266028),
               ("DOR-DEL-DIR-A-001",verified_public_source()[2],554088,240252))
        for name,source,old_size,new_size in cases:
            with self.subTest(task=name):
                baseline=snapshot_source(source)
                expanded=export_source(source)
                compact=compact_graph_xml(expanded)
                self.assertEqual((len(expanded),len(compact)),(old_size,new_size))
                self.assertEqual(expand_compact_graph_xml(compact),expanded)
                out=self.folder/(name+".ifc")
                with self.assertRaises(StandaloneGraphError):
                    compile_compact_graph(compact,out)
                self.assertFalse(out.exists())
                result=compile_compact_graph_source_delta(
                    compact,out,trusted_source=source,
                    source_sha256=baseline.source_sha256)
                self.assertEqual(result["source_schema_findings"],3)
                self.assertEqual(result["candidate_schema_findings"],3)
                self.assertEqual(result["introduced_schema_findings"],0)
                self.assertFalse(result["native_schema_validation_passed"])
                self.assertFalse(result["model_launch_allowed"])
                self.assertEqual(snapshot_source(out).graph_fingerprint,
                                 baseline.graph_fingerprint)
                self.assertTrue(parity_report(source,out)["parity"])
                self.assertEqual(snapshot_source(source).source_sha256,
                                 baseline.source_sha256)
                self.assertGreater(len(compact),32768)
                print("COMPACT_NATIVE",name,old_size,new_size,"PASS",flush=True)


if __name__=="__main__":
    unittest.main()
