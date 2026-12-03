"""Tests for prospective compact common catalog and exact lexical access."""
import json
import unittest
from types import MappingProxyType

from src.runner.compact_source_access_candidate import (
    CompactSourceBundle, CompactReadTranscript, ALL_NAMES,
)
from src.runner.matched_source_access_candidate import SourceText,render
from src.runner.literal_source_search_candidate import SearchableSourceBundle
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest
from src.runtime.ifc_snapshot import snapshot_source
from tests.test_compiler import SOURCE

ARMS=("D_FULL","D_MANAGED","I_NATIVE")


def query(name="full.xml",terms=None,mode="token",start=0,limit=64):
    return {"filename":name,"terms":["#1"] if terms is None else terms,
            "mode":mode,"start":start,"limit":limit}


class CompactAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sha=snapshot_source(SOURCE).source_sha256
        cls.public={"task_id":"owned-calibration","instruction":"Edit wall height",
                    "input_file":"input.ifc"}
        cls.bundle=CompactSourceBundle(SOURCE,cls.public,source_sha=cls.sha)

    def test_common_catalog_preserves_all_previous_source_and_reference_text(self):
        old=SearchableSourceBundle(SOURCE,self.public,source_sha=self.sha)
        b=self.bundle
        self.assertEqual(set(b.files),set(ALL_NAMES))
        for name in old.files:self.assertEqual(old.files[name].raw,b.files[name].raw)
        for key in ("managed_language_spec","common_guidance","source_access_guidance"):
            self.assertIn(old.shared()[key],b.files["language.md"].raw.decode())
        self.assertEqual(b.files["python.md"].raw.decode(),old.native_notes)
        views=[json.loads(b.request(a)) for a in ARMS]
        self.assertEqual(views[0]["shared"],views[1]["shared"])
        self.assertEqual(views[1]["shared"],views[2]["shared"])
        for arm in ARMS:self.assertEqual(old.base(arm),b.base(arm))
        for name in ("language.md","python.md"):
            doc=b.files[name]
            restored="".join(b.read(name,i,i+1)["text"] for i in range(len(doc.lines)))
            self.assertEqual(restored.encode(),doc.raw)

    def test_exact_token_search_excludes_prefix_and_preserves_lines(self):
        b=object.__new__(CompactSourceBundle)
        lines=('#1 #10 #100\n','x#1\n','#1x\n','id="1" #1,\n','#10\n','.*\n')
        b.files=MappingProxyType({"full.xml":SourceText("full.xml","".join(lines).encode(),lines)})
        for mode,expected in (("token",[0,3]),("literal",[0,1,2,3,4])):
            result=b.batch({"queries":[query(mode=mode)],"ranges":[]})["results"][0]
            self.assertEqual([x["line"] for x in result["hits"]],expected)
            self.assertEqual([x["text"] for x in result["hits"]],[lines[i] for i in expected])
        result=b.batch({"queries":[query(terms=[".*"])],"ranges":[]})["results"][0]
        self.assertEqual([x["line"] for x in result["hits"]],[5])

    def test_batch_ordered_pagination_and_read_equivalence(self):
        b=self.bundle
        q=query(terms=["Ifc"],mode="literal",limit=2)
        action={"queries":[q],"ranges":[{"filename":"managed.xml","start":0,"end":2}]}
        reply=b.batch(action)
        self.assertEqual(reply["ranges"][0],b.read("managed.xml",0,2))
        first=reply["results"][0]
        second=b.batch({"queries":[q|{"start":first["next_start"]}],"ranges":[]})["results"][0]
        self.assertLess(first["hits"][-1]["line"],second["hits"][0]["line"])
        self.assertEqual(first["matching_lines_from_start"]-2,second["matching_lines_from_start"])

    def test_reject_invalid_or_oversized_combined_batch(self):
        b=self.bundle
        good={"filename":"managed.xml","start":0,"end":1}
        for a in ({"queries":[],"ranges":[]},{"queries":[query(mode="regex")],"ranges":[]},
                  {"queries":[query(start=True)],"ranges":[]},{"queries":[query(terms=[""])],"ranges":[]},
                  {"queries":[],"ranges":[good]*9},{"queries":[],"ranges":[good|{"filename":"../input.ifc"}]},
                  {"queries":[query(terms=["x","x"])],"ranges":[]},{"queries":[query(terms=["\n"])],"ranges":[]},
                  {"queries":[],"ranges":[],"extra":1}):
            with self.subTest(a=a),self.assertRaises(TextSubmissionBlocked):b.batch(a)
        fake=object.__new__(CompactSourceBundle)
        lines=tuple("x"*5000+"\n" for _ in range(8))
        fake.files={"full.xml":SourceText("full.xml","".join(lines).encode(),lines)}
        with self.assertRaisesRegex(TextSubmissionBlocked,"Combined response"):
            fake.batch({"queries":[],"ranges":[{"filename":"full.xml","start":i,"end":i+1} for i in range(8)]})

    def test_cumulative_gate_and_actual_text_submission(self):
        b=self.bundle
        count=lambda t:len(t.encode())//20+1
        raw=render({"queries":[query(terms=["<Wall "],mode="literal")],"ranges":[]}).encode()
        replies=[]
        for arm in ARMS:
            s=CompactReadTranscript(b,arm,count)
            first=s.start();second=s.read(raw)
            self.assertEqual(s.receipt()["reference_input_tokens"],count(first)+count(second))
            replies.append(json.loads(second)["history"][0]["source_read_response"])
            final=render({"filename":"solution.py" if arm=="I_NATIVE" else "building.xml",
                          "base_sha256":digest(b.base(arm)),
                          "edits":[{"start":0,"end":0,"text":"literal\n"}]}).encode()
            self.assertEqual(s.submit(final),b"literal\n"+b.base(arm))
            self.assertEqual(s.receipt()["reference_output_tokens"],count(raw.decode())+count(final.decode()))
            self.assertFalse(s.receipt()["final_document_validated"])
        self.assertEqual(replies[0],replies[1]);self.assertEqual(replies[1],replies[2])
        s=CompactReadTranscript(b,"D_FULL",lambda t:10001 if '"shared"' in t else 1)
        s.start()
        with self.assertRaisesRegex(TextSubmissionBlocked,"Cumulative"):s.read(raw)
        self.assertEqual(s.receipt()["source_reads"],0)
        self.assertEqual(s.receipt()["reference_output_tokens"],1)
        with self.assertRaises(TextSubmissionBlocked):s.read(raw)


if __name__=="__main__":unittest.main()
