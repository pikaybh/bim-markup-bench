"""Offline integration tests for the prospective v2 development retest."""
import json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import ifcopenshell
from lxml import etree
from tools import external_bim_edit_v2_candidate as v
from tools import exact_text_replacement_candidate as exact
from src.direct_markup.document_edit_candidate import editable_document
from src.runtime.managed_projected_state import Q
from src.runtime.standalone_ifc_graph import Q as FQ
from src.runner.one_shot_text_transport import digest
from src.runner.generated_candidate import MAX_RESULT_BYTES
from src.evaluation.bim_edit_scorer import GraderTask

class V2Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.i=v.Inputs()
        cls.manifest=json.loads(v.MANIFEST.read_bytes())
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
    def item(self,prefix,arm):
        return next(x for x,a in self.i.by_slot.values() if a==arm and x.bundle.source_sha.startswith(prefix))
    def submit(self,item,arm,edit):
        base=item.bundle.base(arm);tree=etree.fromstring(base);edit(tree)
        final=editable_document(arm,etree.tostring(tree,encoding="utf8",xml_declaration=True))
        env=exact.envelope_for_control(arm,base,final)
        return v.admit(item,arm,env)
    def test_frozen_manifest(self):
        m=self.manifest
        self.assertEqual(m["order"],list(self.i.order));self.assertEqual(m["common_sha256"],self.i.common)
        self.assertEqual(len(m["arms"]),33)
        for k,e in self.i.entries.items():
            self.assertEqual(e,{x:m["arms"][k][x] for x in e})
        for path,h in m["engine_sha256"].items():self.assertEqual(digest((v.ROOT/path).read_bytes()),h)
        self.assertEqual(m["reference_sha256"]["external_declarative.md"],digest(v.GUIDE.read_bytes()))
        self.assertEqual(m["result_ifc_byte_cap_all_arms"],MAX_RESULT_BYTES)
        self.assertFalse(m["confirmatory_or_heldout"]);self.assertFalse(m["candidate_execution_authorized"])
        self.assertFalse(m["collection_implemented"]);self.assertEqual(m["provider_calls"],0)
    def test_full_v2_route(self):
        item=self.item("4edfd5c016bf","D_FULL")
        def edit(root):
            n=next(n for n in root[0] if n.tag==FQ+"Wall")
            n.set("Name","s:independent source-only label")
        session,a=self.submit(item,"D_FULL",edit)
        out=self.root/"result.ifc";r=session.compile_accepted(out)
        self.assertEqual(r["route"],"FULL_SOURCE_DELTA")
        self.assertEqual(digest(out.read_bytes()),r["result_sha256"])
        self.assertTrue(any(x.Name=="independent source-only label" for x in ifcopenshell.open(str(out)).by_type("IfcWall")))
        with self.assertRaises(ValueError):session.compile_accepted(self.root/"replay.ifc")
        print("CONTROL FULL_SOURCE_DELTA",r["result_bytes"],flush=True)
    def test_managed_v2_route(self):
        item=self.item("88de67de1f28","D_MANAGED")
        def edit(root):
            n=next(n for n in root[0] if n.tag==Q+"Space")
            n.set("height",str(float(n.get("height"))+.1))
        session,a=self.submit(item,"D_MANAGED",edit)
        out=self.root/"result.ifc";r=session.compile_accepted(out)
        self.assertEqual(r["route"],"EXTENDED_MANAGED")
        self.assertEqual(digest(out.read_bytes()),r["result_sha256"])
        print("CONTROL EXTENDED_MANAGED",r["result_bytes"],flush=True)
    def test_legacy_no_fallback_and_common_cap(self):
        item=self.item("4edfd5c016bf","D_MANAGED")
        def edit(root):
            n=next(n for n in root[0] if n.tag==Q+"Wall")
            n.set("height",str(float(n.get("height"))+.1))
        session,a=self.submit(item,"D_MANAGED",edit)
        self.assertEqual(v.managed_route(item.source,a.final_bytes,item.bundle.source_sha),"LEGACY_MANAGED")
        out=self.root/"reject.ifc"
        with patch.object(v.managed,"compile_managed_state",side_effect=ValueError("legacy rejected")) as old,patch.object(v.extended,"compile_managed_external") as new:
            with self.assertRaises(ValueError):session.compile_accepted(out)
            old.assert_called_once();new.assert_not_called()
        self.assertFalse(out.exists())
        session,a=self.submit(item,"D_MANAGED",edit)
        def oversize(src,raw,dest,*,source_sha):dest.write_bytes(b"x"*(MAX_RESULT_BYTES+1))
        with patch.object(v.managed,"compile_managed_state",side_effect=oversize):
            with self.assertRaises(ValueError):session.compile_accepted(out)
        self.assertFalse(out.exists())
    def test_native_and_grader_seal(self):
        item=self.item("88de67de1f28","I_NATIVE")
        # Source-only no-op native control, not an LLM result or task attempt.
        script=b'import ifcopenshell\nf=ifcopenshell.open("/input/input.ifc")\nf.write("/output/result.ifc")\n'
        raw=exact.envelope_for_control("I_NATIVE",b"",script)
        sess,accepted=v.admit(item,"I_NATIVE",raw)
        with self.assertRaises(ValueError):v.execute_reviewed_native(item,accepted,"0"*64,self.root/"wrong")
        folder=self.root/"native"
        r=v.execute_reviewed_native(item,accepted,digest(script),folder)
        self.assertEqual(r["status"],"NATIVE_OUTPUT_RECOVERED")
        out=folder/"result.ifc"
        # No official GT: independent scorer smoke using a separate source copy.
        ref=self.root/"reference_self.ifc";ref.write_bytes(item.source.read_bytes())
        room=ifcopenshell.open(str(item.source)).by_type("IfcSpace")[0]
        task=GraderTask("SOURCE-ONLY-SELF-CONTROL","update","IfcSpace",(room.GlobalId,))
        grade=v.score_sealed(source=item.source,source_sha=item.bundle.source_sha,reference=ref,reference_sha=digest(ref.read_bytes()),
             result=out,result_sha=r["result_sha256"],task=task)
        self.assertEqual(grade["status"],"INDEPENDENT_IFC_SCORED")
        with self.assertRaises(ValueError):v.score_sealed(source=item.source,source_sha=item.bundle.source_sha,reference=ref,reference_sha="0"*64,
             result=out,result_sha=r["result_sha256"],task=task)
        print("CONTROL NATIVE_AND_GRADER",grade["status"],flush=True)
if __name__=="__main__":unittest.main()
