"""Offline factorial request and contract tests; no provider or worker calls."""
import copy,json,unittest
from collections import Counter
from tempfile import TemporaryDirectory
from pathlib import Path
from lxml import etree
from tools import reference_transport_factorial as c
from tools import reference_transport_candidate as f
from tools import exact_text_replacement_candidate as x
from tools import analyze_creation_guidance_actual as hist
from src.runner.one_shot_text_transport import digest,TextSubmissionBlocked
from src.imperative_control.tool_policy import ALLOWED_IMPORT_ROOTS,preflight_generated_python,ImperativePreflightError
from src.direct_markup.document_edit_candidate import canonical_document
from src.runtime import managed_projected_state as m

PIN="ad484d3b872fe3a1ff77696fb9356a1f1b5caffac357ca805c9433d8daad368f"

class ReferenceTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.entries,cls.reqs=c.build(Path(cls.tmp.name))
        raw=c.MANIFEST.read_bytes()
        assert digest(raw)==PIN
        cls.manifest=json.loads(raw)

    def test_roster_order_and_manifest(self):
        self.assertEqual(len(self.reqs),144)
        self.assertEqual(len(self.entries),12)
        self.assertEqual(len({e["source_sha256"] for e in self.entries}),12)
        self.assertEqual(len({digest(c.p.render(r).encode()) for r in self.reqs.values()}),144)
        for e,expected in zip(self.entries,self.manifest["cases"],strict=True):
            self.assertEqual(e["source_sha256"],expected["source_sha256"])
            self.assertEqual(e["order"],expected["order"])
            self.assertEqual(e["case_spec_sha256"],expected["case_spec_sha256"])
            for cell,r in e["cells"].items():
                for k,v in r.items():self.assertEqual(v,expected["cells"][cell][k])
        self.assertEqual(self.manifest["approved_spend_usd"],"0")
        self.assertEqual(self.manifest["provider_calls"],0)

    def test_transport_factor_isolated(self):
        for e in self.entries:
            for doc in f.DOCS:
                for arm in c.own.ARMS:
                    a,b=(copy.deepcopy(self.reqs[e["task_id"]+"/"+doc+"/"+t+"/"+arm]) for t in f.TRANSPORTS)
                    pa,pb=json.loads(a.pop("input")),json.loads(b.pop("input"))
                    self.assertEqual(a,b)
                    self.assertNotEqual(pa["shared"].pop("transport_contract"),pb["shared"].pop("transport_contract"))
                    self.assertEqual(pa,pb)

    def test_reference_factor_isolated(self):
        for e in self.entries:
            for t in f.TRANSPORTS:
                for arm in c.own.ARMS:
                    a,b=(copy.deepcopy(self.reqs[e["task_id"]+"/"+doc+"/"+t+"/"+arm]) for doc in f.DOCS)
                    pa,pb=json.loads(a.pop("input")),json.loads(b.pop("input"))
                    self.assertEqual(a,b)
                    for s in (pa["shared"],pb["shared"]):
                        for name in ("language.md","python.md"):s["source_text"].pop(name)
                        s["source_catalog"]=[r for r in s["source_catalog"] if r["filename"] not in ("language.md","python.md")]
                    self.assertEqual(pa,pb)

    def test_shared_source_and_no_answer(self):
        for e in self.entries:
            for doc in f.DOCS:
                for t in f.TRANSPORTS:
                    packets=[json.loads(self.reqs[e["task_id"]+"/"+doc+"/"+t+"/"+arm]["input"]) for arm in c.own.ARMS]
                    self.assertTrue(all(p["shared"]==packets[0]["shared"] for p in packets))
                    shared=packets[0]["shared"]
                    self.assertEqual(set(shared["source_text"]),{"full.xml","managed.xml","input.ifc","language.md","python.md","creation_identity_clarification.md"})
                    self.assertEqual(digest(shared["source_text"]["input.ifc"].encode()),e["source_sha256"])
                    self.assertEqual(set(shared["task"]),{"task_id","input_file","instruction"})
                    self.assertNotIn("create",shared["task"])
                    for row in shared["source_catalog"]:
                        raw=shared["source_text"][row["filename"]].encode()
                        self.assertEqual(digest(raw),row["sha256"])

    def test_reference_grammar_and_policy(self):
        refs=f.references("current")
        self.assertIn(b"exactly Elements and",refs["language.md"])
        self.assertIn(b"Do NOT add Levels",refs["language.md"])
        self.assertIn(b"exactly ifcopenshell, math, numpy",refs["python.md"])
        self.assertEqual(ALLOWED_IMPORT_ROOTS,{"ifcopenshell","math","numpy"})
        preflight_generated_python(b"import ifcopenshell\nimport math\nimport numpy\n")
        with self.assertRaises(ImperativePreflightError):preflight_generated_python(b"import os\n")
        for e in self.entries:
            source=Path(self.tmp.name)/e["task_id"]/"input.ifc"
            managed=m.project_managed_state(source,source_sha=e["source_sha256"])
            root=etree.fromstring(managed)
            self.assertEqual([etree.QName(n).localname for n in root],["Elements","Relations"])
            canonical_document("D_MANAGED",managed)
            root.insert(0,etree.Element(m.Q+"Levels"))
            with self.assertRaises(TextSubmissionBlocked):canonical_document("D_MANAGED",etree.tostring(root))

    def test_old_reports_frozen(self):
        old,ev=hist.load()
        self.assertEqual(ev["passed"],20)
        self.assertEqual(ev["failed"],16)
        self.assertEqual(digest(c.prev.MANIFEST.read_bytes()),"a5c5cffc2bd4f60b47bff781f6ead373454fe84276e9a35687afa3a6db2f061e")

if __name__=="__main__":unittest.main()
