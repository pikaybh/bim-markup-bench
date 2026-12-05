"""Local synthetic developer tests for prospective IFC4 managed attributes.
No external data, model invocation or grader. Does not change frozen V2.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import json

import ifcopenshell
from lxml import etree
import numpy as np

from src.runtime import ifc4_managed_attributes_v1 as m
from src.runtime import standalone_ifc_graph as graph
from src.runtime.standalone_object_graph import export_object_source
from tools.bibimbap_v066_ifc4_window_synthetic_host import write_fresh


class IFC4ManagedAttributes(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def fixture(self, unit, axis, tag):
        src = write_fresh(self.folder / (tag + ".ifc"), unit=unit, axis=axis)
        raw = src.read_bytes()
        sha = m.digest(raw)
        xml = m.project_ifc4_managed_attributes(src, source_sha=sha)
        model = ifcopenshell.open(str(src))
        self.assertEqual(len(etree.fromstring(xml)), 3)
        self.assertLess(len(xml), len(export_object_source(src)))
        return src, raw, sha, xml, model

    def test_native_noop_rename_move_all_four_sources(self):
        for unit in ("metre", "millimetre"):
            for axis in ("X", "Y"):
                with self.subTest(unit=unit, axis=axis):
                    tag = unit + axis
                    src, raw, sha, xml, model = self.fixture(unit, axis, tag)
                    dest = self.folder / (tag + "-noop.ifc")
                    r = m.compile_ifc4_managed_attributes(src, xml, dest, source_sha=sha)
                    self.assertEqual(r["changed_fields"], 0)
                    self.assertEqual(graph.export_model(model), graph.export_model(ifcopenshell.open(str(dest))))
                    doc = etree.fromstring(xml)
                    name = doc.find(m.Q + "Object[@kind='Wall']")
                    name.set("name", "Renamed & checked")
                    target = self.folder / (tag + "-name.ifc")
                    r = m.compile_ifc4_managed_attributes(src, m.encode(doc), target, source_sha=sha)
                    self.assertEqual(r["changed_fields"], 1)
                    renamed = ifcopenshell.open(str(src))
                    renamed.by_guid(name.get("ifcGuid")).Name = "Renamed & checked"
                    self.assertEqual(graph.export_model(renamed), graph.export_model(ifcopenshell.open(str(target))))
                    doc = etree.fromstring(xml)
                    row = min(doc.findall(m.Q + "Object[@kind='Opening']"),
                              key=lambda n: float(n.get("localXMetres")))
                    op = model.by_guid(row.get("ifcGuid"))
                    win = op.HasFillings[0].RelatedBuildingElement
                    others = [e for cls in ("IfcOpeningElement", "IfcWindow", "IfcSlab")
                              for e in model.by_type(cls) if e.id() not in (op.id(), win.id())]
                    bounds = {e.id(): m._bounds(e) for e in [op, win] + others}
                    row.set("localXMetres", repr(float(row.get("localXMetres")) + .25))
                    target = self.folder / (tag + "-move.ifc")
                    r = m.compile_ifc4_managed_attributes(src, m.encode(doc), target, source_sha=sha)
                    self.assertEqual(r["changed_fields"], 1)
                    scale = 1.0 if unit == "metre" else .001
                    point = op.ObjectPlacement.RelativePlacement.Location
                    xyz = list(point.Coordinates)
                    xyz[0] += .25 / scale
                    point.Coordinates = tuple(xyz)
                    actual = ifcopenshell.open(str(target))
                    self.assertEqual(graph.export_model(model), graph.export_model(actual))
                    delta = np.array([.25, 0., 0.] if axis == "X" else [0., .25, 0.])
                    for e in (op, win):
                        np.testing.assert_allclose(m._bounds(actual.by_id(e.id())), bounds[e.id()] + delta, atol=1e-6, rtol=0)
                    for e in others:
                        np.testing.assert_allclose(m._bounds(actual.by_id(e.id())), bounds[e.id()], atol=1e-6, rtol=0)
                    self.assertEqual(src.read_bytes(), raw)
                    self.assertEqual(actual.schema_identifier, "IFC4")
                    self.assertFalse(r["model_launch_allowed"])

    def test_malformed_and_unsupported_fail_without_output(self):
        src, raw, sha, xml, model = self.fixture("metre", "X", "bad")
        def check(label, mutate):
            doc = etree.fromstring(xml)
            mutate(doc)
            dest = self.folder / (label + ".ifc")
            with self.subTest(label=label), self.assertRaises(m.IFC4ManagedError):
                m.compile_ifc4_managed_attributes(src, m.encode(doc), dest, source_sha=sha)
            self.assertFalse(dest.exists())
            self.assertEqual(src.read_bytes(), raw)
        def opening(doc):
            return min(doc.findall(m.Q + "Object[@kind='Opening']"), key=lambda n: float(n.get("localXMetres")))
        check("hash", lambda d: d.set("sourceSha256", "0"*64))
        check("graph", lambda d: d.set("sourceGraphSha256", "0"*64))
        check("missing", lambda d: d.remove(d[0]))
        check("extra", lambda d: etree.SubElement(d, m.Q+"Object", ifcGuid="unknown", kind="Wall", name="new"))
        check("duplicate", lambda d: d.append(etree.fromstring(etree.tostring(d[0]))))
        check("opcode", lambda d: etree.SubElement(d, m.Q+"Move"))
        check("kind", lambda d: d[0].set("kind", "Slab"))
        check("field", lambda d: opening(d).set("extrusionDepth", "3.0"))
        check("nonfinite", lambda d: opening(d).set("localXMetres", "NaN"))
        check("too_far", lambda d: opening(d).set("localXMetres", "100.0"))
        check("multiple", lambda d: (opening(d).set("localXMetres", "1.2"), d.find(m.Q+"Object[@kind='Wall']").set("name","different")))
        check("blank_name", lambda d: d.find(m.Q+"Object[@kind='Wall']").set("name",""))
        for i, bad in enumerate((b"<!DOCTYPE a [<!ENTITY x SYSTEM 'file:///x'>]><a/>", b"x"*32769)):
            dest = self.folder / f"raw-{i}.ifc"
            with self.assertRaises(m.IFC4ManagedError):
                m.compile_ifc4_managed_attributes(src, bad, dest, source_sha=sha)
            self.assertFalse(dest.exists())
        dest = self.folder / "existing.ifc"
        dest.write_bytes(b"preserve")
        with self.assertRaises(m.IFC4ManagedError):
            m.compile_ifc4_managed_attributes(src, xml, dest, source_sha=sha)
        self.assertEqual(dest.read_bytes(), b"preserve")
        with self.assertRaises(m.IFC4ManagedError):
            m.compile_ifc4_managed_attributes(src, xml, self.folder / "wrong-source.ifc", source_sha="0"*64)


if __name__ == "__main__":
    unittest.main()
