"""Source-bound positive/negative fixtures; no benchmark target or model output."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
import ifcopenshell
from lxml import etree
from src.runtime import external_source_delta as x,standalone_ifc_graph as g,standalone_object_graph as o
from tools.verify_external_source_delta import OLD,SCREEN,ROOT,digest

class ExternalDelta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old=json.loads(OLD.read_bytes());screen=json.loads(SCREEN.read_bytes())
        cls.sources={r["source_sha256"]:ROOT/"data/ifc"/r["input_path"] for r in screen["rows"] if r.get("source_sha256") in old["sources"]}
        cls.owner_sha=next(k for k,v in old["sources"].items() if any(z["attribute"]=="LastModifyingApplication" for z in v["native_source_validation_findings"]))
        cls.class_sha=next(k for k,v in old["sources"].items() if any(z["attribute"]=="RelatedObjects" for z in v["native_source_validation_findings"]))
        cls.boundary_sha=next(k for k,v in old["sources"].items() if any(z["attribute"]=="IfcCurveBoundedPlane.InnerBoundaries" for z in v["native_source_validation_findings"]))
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.dir=Path(t.name)
    def root(self,sha):
        p=self.sources[sha];self.assertEqual(digest(p.read_bytes()),sha)
        return etree.fromstring(o.export_object_source(p))
    def find(self,root,name,where=lambda n:True):
        return next(n for sec in root for n in sec if n.tag==g.Q+name and where(n))
    def rejected(self,sha,root,mode):
        dest=self.dir/(mode+".ifc")
        with self.assertRaises(g.StandaloneGraphError):
            x.compile_external_object_graph(etree.tostring(root,encoding="utf8",xml_declaration=True),dest,
                trusted_source=self.sources[sha],source_sha256=sha)
        self.assertFalse(dest.exists())
        self.assertEqual(digest(self.sources[sha].read_bytes()),sha)
    def test_owner_modified(self):
        sha=self.owner_sha;r=self.root(sha)
        native=ifcopenshell.open(str(self.sources[sha]))
        ids={str(e.id()) for e in native.by_type("IfcOwnerHistory") if e.LastModifyingApplication and not e.LastModifyingApplication.is_a("IfcApplication")}
        n=self.find(r,"IfcOwnerHistory",lambda n:n.get("id") in ids)
        n.set("LastModifiedDate","123")
        self.rejected(sha,r,"owner-modified")
    def test_classification_duplicate_and_mutated(self):
        sha=self.class_sha
        for mode in ("duplicate","mutate"):
            r=self.root(sha);n=self.find(r,"IfcRelAssociatesClassification",lambda n:n.get("RelatedObjects")=="[]")
            if mode=="duplicate":
                clone=deepcopy(n);clone.set("id",str(max(int(e.get("id")) for sec in r for e in sec)+1));clone.set("GlobalId","s:"+ifcopenshell.guid.new());r[1].append(clone)
            else:n.set("Name","s:changed-defective-record")
            self.rejected(sha,r,mode)
    def test_boundary_changed(self):
        sha=self.boundary_sha;r=self.root(sha)
        n=self.find(r,"IfcCurveBoundedPlane",lambda n:n.get("InnerBoundaries") is None)
        # Follow source-bound plane surface; alter its complete defective context.
        native=ifcopenshell.open(str(self.sources[sha]))
        entity=native.by_id(int(n.get("id")))
        point=next(e for e in native.traverse(entity) if e.is_a("IfcCartesianPoint"))
        p=self.find(r,"IfcCartesianPoint",lambda n:n.get("id")==str(point.id()))
        xyz=json.loads(p.get("Coordinates"));xyz[0]+=0.01;p.set("Coordinates",json.dumps(xyz,separators=(",",":")))
        self.rejected(sha,r,"boundary-context")
    def test_wrong_source_hash(self):
        sha=self.owner_sha;r=self.root(sha);dest=self.dir/"wrong.ifc"
        with self.assertRaises(g.StandaloneGraphError):
            x.compile_external_object_graph(etree.tostring(r),dest,trusted_source=self.sources[sha],source_sha256="0"*64)
        self.assertFalse(dest.exists())
    def test_unknown_defect_rejected(self):
        sha=self.class_sha;r=self.root(sha)
        idx=str(max(int(e.get("id")) for sec in r for e in sec)+1)
        etree.SubElement(r[1],g.Q+"IfcCartesianPoint",id=idx,Coordinates="[]")
        self.rejected(sha,r,"unknown-new-defect")

    def test_bad_owner_new_usage_rejected(self):
        sha=self.owner_sha;r=self.root(sha)
        m=ifcopenshell.open(str(self.sources[sha]))
        bad=next(e for e in m.by_type("IfcOwnerHistory") if e.LastModifyingApplication and not e.LastModifyingApplication.is_a("IfcApplication"))
        target=next(e for e in m.by_type("IfcRoot") if e.OwnerHistory!=bad)
        n=next(n for sec in r for n in sec if n.get("id")==str(target.id()))
        n.set("OwnerHistory","#"+str(bad.id()))
        self.rejected(sha,r,"owner-new-usage")
    def test_existing_object_name_change(self):
        sha=self.owner_sha;r=self.root(sha);n=self.find(r,"Wall")
        idx=int(n.get("id"));n.set("Name","s:source-only independent control")
        dest=self.dir/"edited.ifc"
        report=x.compile_external_object_graph(etree.tostring(r,encoding="utf8",xml_declaration=True),dest,
            trusted_source=self.sources[sha],source_sha256=sha)
        self.assertEqual(report["introduced_schema_findings"],0)
        before=ifcopenshell.open(str(self.sources[sha]));after=ifcopenshell.open(str(dest))
        self.assertEqual(after.by_id(idx).Name,"source-only independent control")
        a=x.records(before);b=x.records(after)
        self.assertEqual(set(a),set(b))
        self.assertEqual({k for k in a if a[k]!=b[k]},{idx})
    def test_control_report_integrity(self):
        from tools.verify_external_source_delta import REPORT
        self.assertEqual(digest(REPORT.read_bytes()),"89546c1648c7b6328139f40c29e4e20add9565261f3480bf83ae1d47a3a55685")
        r=json.loads(REPORT.read_bytes())
        self.assertEqual((r["source_count"],r["noop_pass"],r["point_add_pass"]),(9,9,9))
        self.assertEqual(sum(x["source_findings"] for x in r["sources"].values()),34)
        for v in r["sources"].values():
            for key in ("noop","independent_point_add"):
                self.assertTrue(v[key]["reopened_graph_equal"])
                self.assertEqual(v[key]["introduced_schema_findings"],0)
        self.assertFalse(r["historical_scores_changed"])
        self.assertFalse(r["target_data_read"])

if __name__=="__main__":unittest.main()
