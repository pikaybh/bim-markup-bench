"""Source-only control of managed prospective extension; no target/LLM data."""
import json,unittest,math
from pathlib import Path
from tempfile import TemporaryDirectory
from lxml import etree
import ifcopenshell
from src.runtime.external_managed_state import compile_managed_external,ManagedEditBlocked
from src.runtime.managed_projected_state import project_managed_state,Q
from src.runtime.ifc_projection import project_ifc
from src.runtime.external_source_delta import digest,records
from tools.verify_external_source_delta import ROOT,SCREEN

def encode(r):return etree.tostring(r,encoding="utf-8",xml_declaration=True)
def source_for(prefix):
    r=next(r for r in json.loads(SCREEN.read_bytes())["rows"] if r.get("source_sha256","").startswith(prefix))
    p=ROOT/"data/ifc"/r["input_path"];assert digest(p.read_bytes())==r["source_sha256"]
    return p
class ExternalManaged(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.dir=Path(t.name)
    def edit(self,p):
        sha=digest(p.read_bytes());return sha,etree.fromstring(project_managed_state(p,source_sha=sha))
    def run_edit(self,p,r,name):
        out=self.dir/(name+".ifc");sha=digest(p.read_bytes())
        q=compile_managed_external(p,encode(r),out,source_sha=sha)
        self.assertTrue(q["reprojected_graph_equal"]);self.assertEqual(q["introduced_or_changed_findings"],0);self.assertEqual(digest(p.read_bytes()),sha)
        print("CONTROL",name,json.dumps(q,sort_keys=True),flush=True)
        return out
    def test_space_create_update_delete(self):
        p=source_for("02f704673f0c");sha,r=self.edit(p)
        level=etree.fromstring(project_ifc(p).xml)[0][0].get("id")
        etree.SubElement(r[0],Q+"Space",id="independent_room",level=level,x="100",y="120",z="0",width="3",depth="4",height="2.6")
        a=self.run_edit(p,r,"create_space")
        sha,r=self.edit(a);space=r.find(".//"+Q+"Space");self.assertIsNotNone(space)
        space.set("width","3.5");space.set("x","101")
        b=self.run_edit(a,r,"update_space")
        sha,r=self.edit(b);space=r.find(".//"+Q+"Space");r[0].remove(space)
        c=self.run_edit(b,r,"delete_space")
        self.assertEqual(records(ifcopenshell.open(str(p))),records(ifcopenshell.open(str(c))))
    def test_door_two_source_hosts(self):
        for prefix in ("02f704673f0c","4edfd5c016bf"):
            p=source_for(prefix);sha,r=self.edit(p);m=ifcopenshell.open(str(p))
            walls=[n for n in r[0] if n.tag==Q+"Wall" and not m.by_guid(n.get("ifcGuid")).HasOpenings
                   and math.hypot(float(n.get("x2"))-float(n.get("x1")),float(n.get("y2"))-float(n.get("y1")))>2.0]
            self.assertTrue(walls);w=walls[0]
            etree.SubElement(r[0],Q+"Opening",id="new_void",host=w.get("id"),offset="0.4",sill="0",width="0.7",height="1.8")
            etree.SubElement(r[0],Q+"Door",id="new_door",opening="new_void",width="0.7",height="1.8")
            self.run_edit(p,r,"door_"+prefix)
    def test_existing_room_dependencies_rejected(self):
        p=source_for("2b717cd6c3d9");sha,r=self.edit(p);room=r.find(".//"+Q+"Space");room.set("height","4")
        with self.assertRaises(ManagedEditBlocked):compile_managed_external(p,encode(r),self.dir/"bad.ifc",source_sha=sha)
        self.assertFalse((self.dir/"bad.ifc").exists())
    def test_wrong_hash_and_unsupported_change_rejected(self):
        p=source_for("02f704673f0c");sha,r=self.edit(p)
        with self.assertRaises(ManagedEditBlocked):compile_managed_external(p,encode(r),self.dir/"bad.ifc",source_sha="0"*64)
        wall=r.find(".//"+Q+"Wall");wall.set("height","4.2")
        with self.assertRaises(ManagedEditBlocked):compile_managed_external(p,encode(r),self.dir/"bad.ifc",source_sha=sha)
        self.assertFalse((self.dir/"bad.ifc").exists())

    def test_door_mismatch_and_overlap_rejected(self):
        p=source_for("02f704673f0c");sha,r=self.edit(p);m=ifcopenshell.open(str(p))
        w=next(n for n in r[0] if n.tag==Q+"Wall" and not m.by_guid(n.get("ifcGuid")).HasOpenings
               and math.hypot(float(n.get("x2"))-float(n.get("x1")),float(n.get("y2"))-float(n.get("y1")))>2)
        host=w.get("id")
        def add_pair(doc,tag,width):
            etree.SubElement(doc[0],Q+"Opening",id=tag+"_void",host=host,offset="0.4",sill="0",width="0.7",height="1.8")
            etree.SubElement(doc[0],Q+"Door",id=tag+"_door",opening=tag+"_void",width=width,height="1.8")
        add_pair(r,"bad","0.6")
        out=self.dir/"bad.ifc"
        with self.assertRaises(ManagedEditBlocked):compile_managed_external(p,encode(r),out,source_sha=sha)
        self.assertFalse(out.exists())
        r.find(".//"+Q+"Door[@id='bad_door']").set("width","0.7")
        a=self.run_edit(p,r,"overlap_baseline")
        sha,r=self.edit(a)
        add_pair(r,"overlap","0.7")
        with self.assertRaises(ManagedEditBlocked):compile_managed_external(a,encode(r),out,source_sha=sha)
        self.assertFalse(out.exists())
        self.assertEqual(digest(a.read_bytes()),sha)

if __name__=="__main__":unittest.main()
