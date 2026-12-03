"""Source-defect aware standalone XML: offline calibration, no model trials."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import ifcopenshell
import ifcopenshell.validate
from lxml import etree

from src.runtime.standalone_ifc_graph import (
    Q, StandaloneGraphError, export_source, compile_standalone_graph,
    compile_standalone_graph_source_delta,
)
from src.runtime.ifc_snapshot import snapshot_source
from tests.oracles.python.independent_ifc_checker import parity_report
from tests.test_compiler import SOURCE
from tools.verify_prompt_grounded_window_pair import verified_public_task_and_source
from tools.verify_public_door_delete_gate import verified_public_source
from tools.bibimbap_v055_production_schema_gate import production_native_schema_delta_v055


def encode(root):
    return etree.tostring(root,encoding="utf-8",xml_declaration=True)


class StandaloneSourceDeltaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=verified_public_task_and_source()[1]
        cls.baseline=snapshot_source(cls.source)
        cls.xml=export_source(cls.source)
        model=ifcopenshell.open(str(cls.source))
        logger=ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(model,logger,express_rules=False)
        cls.bad_ids=tuple(x["instance"].id() for x in logger.statements)
        assert len(cls.bad_ids)==3

    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)

    def compile(self,raw,dest,source=None,digest=None):
        return compile_standalone_graph_source_delta(
            raw,dest,trusted_source=source or self.source,
            source_sha256=digest or self.baseline.source_sha256)

    def test_real_two_source_reconstruction_no_new_defects(self):
        for source in (self.source,verified_public_source()[2]):
            with self.subTest(source_schema=snapshot_source(source).ifc_schema):
                baseline=snapshot_source(source)
                raw=export_source(source)
                dest=self.folder/(str(len(raw))+".ifc")
                with self.assertRaises(StandaloneGraphError):
                    compile_standalone_graph(raw,dest)
                self.assertFalse(dest.exists())
                report=self.compile(raw,dest,source,baseline.source_sha256)
                self.assertEqual(report["source_schema_findings"],3)
                self.assertEqual(report["candidate_schema_findings"],3)
                self.assertEqual(report["introduced_schema_findings"],0)
                self.assertFalse(report["native_schema_validation_passed"])
                self.assertFalse(report["original_ifc_used_to_reconstruct"])
                self.assertFalse(report["model_launch_allowed"])
                self.assertTrue(report["reopened_graph_equal"])
                self.assertEqual(snapshot_source(dest).graph_fingerprint,
                                 baseline.graph_fingerprint)
                self.assertTrue(parity_report(source,dest)["parity"])
                independent=production_native_schema_delta_v055(
                    source,dest,source_sha=baseline.source_sha256)
                self.assertEqual(independent["introduced_schema_error_count"],0)
                self.assertEqual(snapshot_source(source).source_sha256,
                                 baseline.source_sha256)

    def test_actual_edit_preserves_existing_findings(self):
        native=ifcopenshell.open(str(self.source))
        wall=native.by_type("IfcWall")[0]
        root=etree.fromstring(self.xml)
        row=root.find(Q+"Entity[@id='"+str(wall.id())+"']")
        attr=row.find(Q+"Attribute[@name='Name']")
        attr.remove(attr[0]);etree.SubElement(attr,Q+"Text").text="Offline calibration wall"
        dest=self.folder/"edited.ifc"
        report=self.compile(encode(root),dest)
        self.assertEqual(report["candidate_schema_findings"],3)
        wall.Name="Offline calibration wall"
        manual=self.folder/"manual.ifc";native.write(str(manual))
        self.assertEqual(snapshot_source(dest).graph_fingerprint,
                         snapshot_source(manual).graph_fingerprint)
        self.assertTrue(parity_report(dest,manual)["parity"])

    def test_new_error_and_same_count_changed_identity_rejected(self):
        for mode in ("clone_error","move_error_identity","changed_owner_record",
                     "changed_reference_target","new_usage","unknown_schema_error"):
            with self.subTest(mode=mode):
                root=etree.fromstring(self.xml)
                bad=root.find(Q+"Entity[@id='"+str(self.bad_ids[0])+"']")
                new_id=str(max(int(e.get("id")) for e in root)+1)
                if mode=="clone_error":
                    clone=deepcopy(bad);clone.set("id",new_id);root.append(clone)
                elif mode=="move_error_identity":
                    old=bad.get("id");bad.set("id",new_id)
                    for ref in root.iter(Q+"Ref"):
                        if ref.get("id")==old:ref.set("id",new_id)
                elif mode=="changed_owner_record":
                    attr=bad.find(Q+"Attribute[@name='LastModifiedDate']")
                    attr.remove(attr[0]);etree.SubElement(attr,Q+"Integer").text="123"
                elif mode=="changed_reference_target":
                    ref=bad.find(Q+"Attribute[@name='LastModifyingApplication']/"+Q+"Ref")
                    other=next(e for e in root if e.get("type")=="IfcCartesianPoint"
                               and e.get("id")!=ref.get("id"))
                    ref.set("id",other.get("id"))
                elif mode=="new_usage":
                    owner=bad.get("id")
                    for e in root:
                        attr=e.find(Q+"Attribute[@name='OwnerHistory']")
                        if attr is not None and (attr[0].tag!=Q+"Ref"
                                                  or attr[0].get("id")!=owner):
                            attr.remove(attr[0]);etree.SubElement(attr,Q+"Ref",id=owner)
                            break
                    else:self.fail("No independent owner usage")
                else:
                    wall=next(e for e in root if e.get("type")=="IfcWall")
                    attr=wall.find(Q+"Attribute[@name='ObjectPlacement']")
                    other=next(e for e in root if e.get("type")=="IfcCartesianPoint")
                    attr.remove(attr[0]);etree.SubElement(attr,Q+"Ref",id=other.get("id"))
                dest=self.folder/(mode+".ifc")
                with self.assertRaises(StandaloneGraphError):
                    self.compile(encode(root),dest)
                self.assertFalse(dest.exists())

    def test_sha_mismatch_and_clean_source_cannot_admit_defective_result(self):
        dest=self.folder/"invalid.ifc"
        with self.assertRaises(StandaloneGraphError):
            self.compile(self.xml,dest,digest="a"*64)
        self.assertFalse(dest.exists())
        with self.assertRaises(StandaloneGraphError):
            self.compile(self.xml,dest,SOURCE,snapshot_source(SOURCE).source_sha256)
        self.assertFalse(dest.exists())

    def test_clean_source_still_strict(self):
        dest=self.folder/"clean.ifc"
        baseline=snapshot_source(SOURCE)
        report=self.compile(export_source(SOURCE),dest,SOURCE,baseline.source_sha256)
        self.assertTrue(report["native_schema_validation_passed"])
        self.assertEqual(report["source_schema_findings"],0)
        self.assertEqual(report["candidate_schema_findings"],0)
        self.assertEqual(snapshot_source(dest).graph_fingerprint,
                         baseline.graph_fingerprint)


if __name__=="__main__":
    unittest.main()
