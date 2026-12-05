"""Developer-only sealed native IFC4 grade controls; no model or GT data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import unittest

import ifcopenshell
from lxml import etree
from unittest.mock import patch

from src.evaluation import ifc4_update_spec_v1 as grade
from src.runtime import ifc4_managed_attributes_v1 as managed
from tools.bibimbap_v066_ifc4_window_synthetic_host import write_fresh


class IFC4UpdateSpec(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)

    def source(self, tag, unit="metre", axis="X"):
        path = write_fresh(self.d / (tag + "-source.ifc"), unit=unit, axis=axis)
        f = ifcopenshell.open(str(path))
        return path, f, grade._hash(path)

    def grade(self, src, sha, result, intent, status, result_sha=None):
        outcome = grade.grade(source_path=src, source_sha=sha, candidate_path=result,
                              candidate_sha=result_sha or grade._hash(result), intent=intent)
        self.assertEqual(outcome["status"], status, outcome)
        self.assertEqual(outcome["strict_pass"], status == "PASS")
        self.assertFalse(outcome["official_equivalence"])
        self.assertEqual(grade._hash(src), sha)
        return outcome

    def test_native_rename_and_move_both_arms_four_sources(self):
        for unit in ("metre", "millimetre"):
            for axis in ("X", "Y"):
                with self.subTest(unit=unit, axis=axis):
                    tag = unit + axis
                    src, f, sha = self.source(tag, unit, axis)
                    raw = managed.project_ifc4_managed_attributes(src, source_sha=sha)
                    doc = etree.fromstring(raw)
                    wall = f.by_type("IfcWall")[0]
                    name = "Independent intent"
                    intent = grade.Intent(wall.GlobalId, "wall_name", new_name=name)
                    doc.find(managed.Q+"Object[@kind='Wall']").set("name", name)
                    d_result = self.d / (tag+"-d-rename.ifc")
                    managed.compile_ifc4_managed_attributes(src, managed.encode(doc), d_result, source_sha=sha)
                    f.by_guid(wall.GlobalId).Name = name
                    i_result = self.d / (tag+"-i-rename.ifc")
                    f.write(str(i_result))
                    self.grade(src, sha, d_result, intent, "PASS")
                    self.grade(src, sha, i_result, intent, "PASS")
                    doc = etree.fromstring(raw)
                    row = min(doc.findall(managed.Q+"Object[@kind='Opening']"),
                              key=lambda n: float(n.get("localXMetres")))
                    gid = row.get("ifcGuid")
                    delta = (.25, 0., 0.) if axis == "X" else (0., .25, 0.)
                    intent = grade.Intent(gid, "hosted_opening_translation", world_delta_m=delta)
                    row.set("localXMetres", repr(float(row.get("localXMetres")) + .25))
                    d_result = self.d / (tag+"-d-move.ifc")
                    managed.compile_ifc4_managed_attributes(src, managed.encode(doc), d_result, source_sha=sha)
                    f = ifcopenshell.open(str(src))
                    point = f.by_guid(gid).ObjectPlacement.RelativePlacement.Location
                    x, y, z = point.Coordinates
                    point.Coordinates = (x+(.25 if unit=="metre" else 250.), y, z)
                    i_result = self.d / (tag+"-i-move.ifc")
                    f.write(str(i_result))
                    self.grade(src, sha, d_result, intent, "PASS")
                    self.grade(src, sha, i_result, intent, "PASS")
                    # STEP labels change without altering typed references.
                    renamed = self.d / (tag+"-reindexed.ifc")
                    data = i_result.read_text(encoding="utf8")
                    renamed.write_text(re.sub(r"#(\d+)", lambda m: "#"+str(int(m[1])+1000), data),
                                       encoding="utf8")
                    self.grade(src, sha, renamed, intent, "PASS")

    def test_wrong_intent_collateral_and_native_rejections(self):
        src, f, sha = self.source("negative")
        op = min(f.by_type("IfcOpeningElement"), key=lambda e: e.ObjectPlacement.RelativePlacement.Location.Coordinates[0])
        gid = op.GlobalId
        intent = grade.Intent(gid, "hosted_opening_translation", world_delta_m=(.25,0.,0.))
        def native(label, mutate):
            f = ifcopenshell.open(str(src))
            mutate(f)
            p = self.d / (label+".ifc")
            f.write(str(p))
            return p
        def move(f, amount=.25):
            point = f.by_guid(gid).ObjectPlacement.RelativePlacement.Location
            x,y,z = point.Coordinates
            point.Coordinates = (x+amount,y,z)
        cases = {
            "noop": lambda f: None,
            "wrong": lambda f: move(f,.15),
            "collateral": lambda f: (move(f), setattr(f.by_type("IfcSlab")[0],"Name","tamper")),
            "orphan": lambda f: (move(f), f.createIfcCartesianPoint((1.,2.,3.))),
            "dependency": lambda f: (move(f), setattr(f.by_guid(gid).HasFillings[0].RelatedBuildingElement.ObjectPlacement,"PlacementRelTo",None)),
            "identity": lambda f: (move(f), setattr(f.by_type("IfcSlab")[0],"GlobalId",ifcopenshell.guid.new())),
        }
        for label, mutate in cases.items():
            with self.subTest(label=label):
                self.grade(src,sha,native(label,mutate),intent,"FAIL")
        valid = native("valid",move)
        self.grade(src,sha,valid,intent,"PASS")
        self.grade(src,sha,valid,intent,"FAIL",result_sha="0"*64)
        broken = self.d / "broken.ifc"
        broken.write_bytes(b"not IFC")
        self.grade(src,sha,broken,intent,"FAIL")
        self.grade(src,sha,src,intent,"FAIL")
        offaxis = grade.Intent(gid,"hosted_opening_translation",world_delta_m=(0.,.25,0.))
        self.grade(src,sha,valid,offaxis,"BLOCKED_SOURCE")
        with patch.object(grade,"MAX_SEARCH",0):
            self.grade(src,sha,valid,intent,"UNRESOLVED")


if __name__ == "__main__":
    unittest.main()
