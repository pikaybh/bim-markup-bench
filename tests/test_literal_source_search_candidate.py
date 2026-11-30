"""Literal search mechanics and shared budget fail-closed regression."""
import json
import unittest

from src.runner.literal_source_search_candidate import (
    SearchableSourceBundle,OfflineSearchTranscript,MAX_QUERIES,MAX_TERMS,
)
from src.runner.matched_source_access_candidate import render,SOURCE_NAMES,SourceText
from src.runner.one_shot_text_transport import TextSubmissionBlocked
from src.runtime.ifc_snapshot import snapshot_source
from tests.test_compiler import SOURCE

ARMS=("D_FULL","D_MANAGED","I_NATIVE")


def q(filename="full.xml",terms=None,start=0,limit=16):
    return {"filename":filename,"terms":["Ifc"] if terms is None else terms,
            "start":start,"limit":limit}


class LiteralSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sha=snapshot_source(SOURCE).source_sha256
        cls.payload={"task_id":"own-source","instruction":"Edit wall height",
                     "input_file":"input.ifc"}
        cls.b=SearchableSourceBundle(SOURCE,cls.payload,source_sha=cls.sha)

    def test_literal_pagination_exact_no_duplicate_or_skipped_lines(self):
        for name in SOURCE_NAMES:
            with self.subTest(name=name):
                doc=self.b.files[name]
                expected=[{"line":i,"text":s} for i,s in enumerate(doc.lines) if "Ifc" in s or "IFC" in s]
                got=[];start=0
                while start is not None:
                    result=self.b.search([q(name,["Ifc","IFC"],start,3)])["results"][0]
                    self.assertEqual(result["matching_lines_from_start"],len(expected)-len(got))
                    self.assertEqual(result["sha256"],doc.metadata()["sha256"])
                    got.extend(result["hits"])
                    start=result["next_start"]
                self.assertEqual(got,expected)

    def test_no_regex_or_implicit_task_selection(self):
        for term in (".*","nonexistent!","[abc]","#"):
            out=self.b.search([q(terms=[term],limit=64)])["results"][0]
            expected=[i for i,s in enumerate(self.b.files["full.xml"].lines) if term in s]
            self.assertEqual(out["matching_lines_from_start"],len(expected))
            self.assertEqual([h["line"] for h in out["hits"]],expected[:64])
        other=SearchableSourceBundle(SOURCE,self.payload|{"instruction":"Delete door"},
                                    source_sha=self.sha)
        queries=[q("full.xml",["IfcWall","<Wall "]),q("managed.xml",["Wall"])]
        self.assertEqual(self.b.search(queries),other.search(queries))

    def test_reject_bad_queries(self):
        bad=[[],[q()]* (MAX_QUERIES+1),[q("../input.ifc")],[q("grader.json")],
             [q(terms=[])],[q(terms=["x"]*(MAX_TERMS+1))],[q(terms=["x","x"])],
             [q(terms=["\n"])],[q(terms=["한"*100])],[q(terms=[1])],
             [q(start=True)],[q(start=-1)],[q(start=999999)],
             [q(limit=0)],[q(limit=True)],[q(limit=65)],
             [q()|{"regex":True}], [q()|{"terms":"Ifc"}]]
        for queries in bad:
            with self.subTest(queries=queries),self.assertRaises(TextSubmissionBlocked):
                self.b.search(queries)

    def test_oversized_response_is_rejected_not_silently_truncated(self):
        # Synthetic oversized source lines; no source files or private paths.
        b=object.__new__(SearchableSourceBundle)
        lines=tuple("literal "+("x"*2048)+"\n" for _ in range(32))
        b.files={"full.xml":SourceText("full.xml","".join(lines).encode(),lines)}
        with self.assertRaisesRegex(TextSubmissionBlocked,"response exceeds byte"):
            b.search([q(terms=["literal"],limit=32)])
        reply=b.search([q(terms=["literal"],limit=2)])["results"][0]
        self.assertEqual(len(reply["hits"]),2)
        self.assertEqual(reply["matching_lines_from_start"],32)
        self.assertEqual(reply["next_start"],2)

    def test_shared_results_and_exact_repeated_request_accounting(self):
        count=lambda t:len(t.encode("utf8"))//20+1
        raw=render({"queries":[q("full.xml",["<Wall "]),q("managed.xml",["<Wall "])]}).encode()
        results=[]
        for arm in ARMS:
            session=OfflineSearchTranscript(self.b,arm,count)
            first=session.start()
            second=session.read(raw)
            third=session.read(render({"filename":"full.xml","start":0,"end":2}).encode())
            receipt=session.receipt()
            self.assertEqual(receipt["reference_input_tokens"],sum(map(count,(first,second,third))))
            self.assertEqual(receipt["source_reads"],2)
            self.assertFalse(receipt["model_launch_allowed"])
            results.append(json.loads(second)["history"][0]["source_read_response"])
        self.assertEqual(results[0],results[1])
        self.assertEqual(results[1],results[2])

    def test_failed_budget_and_bad_search_consume_response(self):
        raw=render({"queries":[q(terms=["<Wall "])]}).encode()
        session=OfflineSearchTranscript(self.b,"D_FULL",
              lambda t:10001 if '"shared"' in t else 9)
        session.start()
        with self.assertRaisesRegex(TextSubmissionBlocked,"Cumulative reference input"):
            session.read(raw)
        receipt=session.receipt()
        self.assertEqual(receipt["reference_output_tokens"],9)
        self.assertEqual(receipt["source_reads"],0)
        self.assertTrue(receipt["failed"])
        with self.assertRaises(TextSubmissionBlocked):session.read(raw)
        session=OfflineSearchTranscript(self.b,"I_NATIVE",lambda t:1)
        session.start()
        with self.assertRaises(TextSubmissionBlocked):
            session.read(b'{"queries":[],"queries":[]}')
        self.assertTrue(session.receipt()["failed"])


if __name__=="__main__":unittest.main()
