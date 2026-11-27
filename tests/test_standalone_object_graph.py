"""Object-level whole-graph v3 calibration, no model/GT/official score."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import unittest

import ifcopenshell
from lxml import etree

from src.runtime import standalone_ifc_graph as g
from src.runtime import standalone_object_graph as o
from src.runtime.ifc_snapshot import snapshot_source
from src.runtime.ifc_projection import project_ifc
from src.runtime.managed_projected_state import project_managed_state,compile_managed_state,Q as MQ
from src.evaluation.three_case_source_rubric import score_source_relative
from tests.oracles.python.independent_ifc_checker import parity_report
from tests.test_compiler import SOURCE
from tools import verify_prompt_grounded_window_pair as win
from tools.verify_public_door_delete_gate import verified_public_source


def encode(doc):
    return etree.tostring(doc,encoding="utf-8",xml_declaration=True)


class ObjectGraphTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)
        self.digest=snapshot_source(SOURCE).source_sha256
        self.v2=g.export_compact_source(SOURCE)
        self.v3=o.lift_object_graph(self.v2)

    def test_full_inverse_and_no_source_reconstruction(self):
        src=self.folder/"temporary.ifc"
        shutil.copyfile(SOURCE,src)
        raw=o.export_object_source(src)
        src.unlink()
        self.assertEqual(raw,self.v3)
        self.assertEqual(o.expand_object_graph(raw),self.v2)
        root=etree.fromstring(raw)
        self.assertEqual(Counter(n.tag[len(o.Q):] for n in root[0]),
            {"Wall":1,"Slab":1,"Column":1,"Space":1,"Opening":2,"Window":1,"Door":1})
        self.assertEqual(len(root[1]),130)
        out=self.folder/"new.ifc"
        report=o.compile_object_graph(raw,out)
        self.assertFalse(report["original_ifc_required"])
        self.assertEqual(snapshot_source(out).graph_fingerprint,
                         snapshot_source(SOURCE).graph_fingerprint)
        self.assertTrue(parity_report(SOURCE,out)["parity"])

    def test_three_representations_actual_wall_geometry(self):
        model=ifcopenshell.open(str(SOURCE))
        wall=model.by_type("IfcWall")[0]
        solid=next(i for r in wall.Representation.Representations
                   for i in r.Items if i.is_a("IfcExtrudedAreaSolid"))
        # Independent, declarative object and managed-state edits.
        a=etree.fromstring(self.v3)
        element=a.find(".//"+o.Q+"Wall")
        self.assertEqual(element.get("extrusionDepth"),"3.0")
        element.set("extrusionDepth","3.3")
        d=self.folder/"whole.ifc"
        o.compile_object_graph(encode(a),d)
        b=etree.fromstring(project_managed_state(SOURCE,source_sha=self.digest))
        b.find(".//"+MQ+"Wall").set("height","3.3")
        managed=self.folder/"managed.ifc"
        compile_managed_state(SOURCE,encode(b),managed,source_sha=self.digest)
        # Independent native Python.
        solid.Depth=3.3
        i=self.folder/"manual.ifc";model.write(str(i))
        for output in (d,managed):
            self.assertTrue(parity_report(output,i)["parity"])
        self.assertEqual(snapshot_source(d).graph_fingerprint,
                         snapshot_source(i).graph_fingerprint)
        self.assertEqual(snapshot_source(SOURCE).source_sha256,self.digest)

    def test_duplicate_missing_invalid_or_shared_lifted_geometry_rejected(self):
        for mode in ("missing_field","duplicate_depth","negative_depth",
                     "bad_coordinates","object_in_resources","unknown_object",
                     "shared_solid","shared_point","nested_command","duplicate_id",
                     "deep_reference"):
            with self.subTest(mode=mode):
                root=etree.fromstring(self.v3)
                wall=root[0].find(o.Q+"Wall")
                slab=root[0].find(o.Q+"Slab")
                resources={n.get("id"):n for n in root[1]}
                if mode=="missing_field":del wall.attrib["extrusionDepth"]
                elif mode=="duplicate_depth":
                    solid=next(n for n in root[1] if n.tag==o.Q+"IfcExtrudedAreaSolid"
                               and "Depth" not in n.attrib)
                    solid.set("Depth","3.0")
                elif mode=="negative_depth":wall.set("extrusionDepth","-1.0")
                elif mode=="bad_coordinates":wall.set("localOrigin","[1.0,2.0]")
                elif mode=="object_in_resources":
                    root[0].remove(wall);wall.tag=o.Q+"IfcWall";root[1].append(wall)
                elif mode=="unknown_object":wall.tag=o.Q+"Unknown"
                elif mode=="shared_solid":
                    slab.set("Representation",wall.get("Representation"))
                elif mode=="shared_point":
                    slab.set("ObjectPlacement",wall.get("ObjectPlacement"))
                elif mode=="nested_command":etree.SubElement(wall,o.Q+"Move")
                elif mode=="duplicate_id":slab.set("id",wall.get("id"))
                else:wall.set("Name","["*30+"1"+"]"*30)
                out=self.folder/(mode+".ifc")
                with self.assertRaises(g.StandaloneGraphError):
                    o.compile_object_graph(encode(root),out)
                self.assertFalse(out.exists())

    def test_actual_public_window_move_three_controls(self):
        public,source,digest=win.verified_public_task_and_source()
        before=snapshot_source(source)
        native=ifcopenshell.open(str(source))
        instruction=win.parse_public_window_move(public["instruction"])
        window,opening,host,dx=win._native_prompt_bindings(native,instruction)
        whole=etree.fromstring(o.export_object_source(source))
        target=whole.find(".//"+o.Q+"Opening[@id='"+str(opening.id())+"']")
        self.assertIsNotNone(target)
        self.assertIsNotNone(target.get("localOrigin"))
        xyz=json.loads(target.get("localOrigin"))
        xyz[0]+=dx
        target.set("localOrigin",json.dumps(xyz,separators=(",",":")))
        a=self.folder/"object-native.ifc"
        report=o.compile_object_graph_source_delta(
            encode(whole),a,trusted_source=source,source_sha256=digest)
        self.assertEqual(report["introduced_schema_findings"],0)
        managed=etree.fromstring(project_managed_state(source,source_sha=digest))
        match=managed.find(".//"+MQ+"Opening[@ifcGuid='"+instruction.opening_guid+"']")
        from decimal import Decimal
        match.set("offset",format(Decimal(match.get("offset"))+instruction.positive_world_y_m,"f"))
        b=self.folder/"managed-native.ifc"
        compile_managed_state(source,encode(managed),b,source_sha=digest)
        c=self.folder/"manual-native.ifc"
        win.manual_ifc_reference(source,c,"MOVE_OPENING",
                                 target_guid=instruction.opening_guid,delta_x=dx)
        for candidate in (a,b,c):
            self.assertTrue(parity_report(candidate,c)["parity"])
            grade=score_source_relative(public["task_id"],source,candidate,public["instruction"])
            self.assertTrue(grade["source_relative_native_checks_pass"])
            self.assertIsNone(grade["official_bim_edit_score"])
        self.assertEqual(snapshot_source(a).graph_fingerprint,
                         snapshot_source(c).graph_fingerprint)
        self.assertEqual(snapshot_source(source).source_sha256,before.source_sha256)
        print("PUBLIC_WINDOW_V3_MANAGED_NATIVE_PASS",flush=True)

    def test_original_inventory_coverage_and_exact_reconstruction(self):
        for source,v2size,v3size,count,depths,origins in (
            (win.verified_public_task_and_source()[1],266028,266021,19,4,13),
            (verified_public_source()[2],240252,240261,13,3,7),
        ):
            with self.subTest(size=v2size):
                baseline=snapshot_source(source)
                compact=g.export_compact_source(source)
                obj=o.lift_object_graph(compact)
                self.assertEqual((len(compact),len(obj)),(v2size,v3size))
                self.assertEqual(o.expand_object_graph(obj),compact)
                root=etree.fromstring(obj)
                self.assertEqual(len(root[0]),count)
                self.assertEqual(sum("extrusionDepth" in n.attrib for n in root[0]),depths)
                self.assertEqual(sum("localOrigin" in n.attrib for n in root[0]),origins)
                out=self.folder/(str(v2size)+".ifc")
                report=o.compile_object_graph_source_delta(
                    obj,out,trusted_source=source,source_sha256=baseline.source_sha256)
                self.assertEqual(report["candidate_schema_findings"],3)
                self.assertEqual(snapshot_source(out).graph_fingerprint,baseline.graph_fingerprint)
                self.assertTrue(parity_report(source,out)["parity"])


if __name__=="__main__":
    unittest.main()
