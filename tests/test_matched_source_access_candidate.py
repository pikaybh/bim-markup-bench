"""Source-only observation and cumulative budget tests, no provider."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.runner.matched_source_access_candidate import (
    MatchedSourceBundle, OfflineReadTranscript, measure_static, render, SOURCE_NAMES,
    INPUT_CAP,OUTPUT_CAP,
)
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest
from src.runtime.ifc_snapshot import snapshot_source
from tests.test_compiler import SOURCE

ARMS=("D_FULL","D_MANAGED","I_NATIVE")


class MatchedAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sha=snapshot_source(SOURCE).source_sha256
        cls.payload={"task_id":"own-fixture","instruction":"Edit wall height",
                     "input_file":"input.ifc"}
        cls.bundle=MatchedSourceBundle(SOURCE,cls.payload,source_sha=cls.sha)

    def test_exact_common_source_inventory_and_arm_targets(self):
        b=self.bundle
        views=[json.loads(b.request(a,complete=True)) for a in ARMS]
        self.assertEqual(views[0]["shared"],views[1]["shared"])
        self.assertEqual(views[1]["shared"],views[2]["shared"])
        self.assertEqual(set(views[0]["shared"]["source_text"]),set(SOURCE_NAMES))
        self.assertEqual(b.files["input.ifc"].raw,SOURCE.read_bytes())
        self.assertEqual(b.base("D_FULL"),b.files["full.xml"].raw)
        self.assertEqual(b.base("D_MANAGED"),b.files["managed.xml"].raw)
        self.assertEqual(b.base("I_NATIVE"),b"")
        for a,v in zip(ARMS,views):
            self.assertEqual(v["treatment"]["base_sha256"],digest(b.base(a)))
        self.assertNotIn(str(SOURCE),b.request("D_FULL",complete=True))

    def test_read_all_ranges_identical_reconstruction(self):
        for name in SOURCE_NAMES:
            doc=self.bundle.files[name]
            joined="".join(self.bundle.read(name,i,i+1)["text"] for i in range(len(doc.lines)))
            self.assertEqual(joined.encode("utf8"),doc.raw)
        for args in (("../input.ifc",0,1),("grader.json",0,1),("full.xml",True,1),
                     ("full.xml",-1,1),("full.xml",0,0),("full.xml",0,99999)):
            with self.subTest(args=args),self.assertRaises(TextSubmissionBlocked):
                self.bundle.read(*args)

    def test_wrong_source_and_private_fields_rejected(self):
        with self.assertRaises(TextSubmissionBlocked):
            MatchedSourceBundle(SOURCE,self.payload,source_sha="0"*64)
        with self.assertRaises(ValueError):
            MatchedSourceBundle(SOURCE,self.payload|{"ground_truth_ifc":"secret"},source_sha=self.sha)

    def test_static_reference_cap_exact_boundary(self):
        for n in (INPUT_CAP,INPUT_CAP+1):
            result=measure_static(self.bundle,"D_FULL",lambda text:n)
            self.assertEqual(result["reference_input_cap_pass"],n==INPUT_CAP)
            self.assertIsNone(result["actual_provider_input_tokens"])
            self.assertFalse(result["model_launch_allowed"])

    def test_repeated_history_counted_and_no_second_submission(self):
        b=self.bundle
        # Synthetic counter only, NOT a reference BPE measurement.
        count=lambda text:len(text.encode("utf8"))//20+1
        for arm in ARMS:
            s=OfflineReadTranscript(b,arm,count)
            first=s.start()
            action=render({"filename":"full.xml","start":0,"end":2}).encode()
            second=s.read(action)
            third=s.read(action)
            self.assertEqual(len(json.loads(third)["history"]),2)
            receipt=s.receipt()
            self.assertEqual(receipt["reference_input_tokens"],sum(map(count,(first,second,third))))
            self.assertEqual(receipt["reference_output_tokens"],2*count(action.decode()))
            filename="solution.py" if arm=="I_NATIVE" else "building.xml"
            raw=render({"filename":filename,"base_sha256":digest(b.base(arm)),
                        "edits":[{"start":0,"end":0,"text":"literal\n"}]}).encode()
            final=s.submit(raw)
            self.assertEqual(final,b"literal\n"+b.base(arm))
            self.assertTrue(s.receipt()["text_submission_finished"])
            self.assertFalse(s.receipt()["native_execution_authorized"])
            with self.assertRaises(TextSubmissionBlocked):s.submit(raw)

    def test_input_and_output_budget_fail_closed(self):
        b=self.bundle
        raw=render({"filename":"full.xml","start":0,"end":2}).encode()
        # Each individual request fits; sum of repeated context does not.
        s=OfflineReadTranscript(b,"D_FULL",lambda t:10001 if "shared" in t else 1)
        s.start()
        with self.assertRaisesRegex(TextSubmissionBlocked,"Cumulative reference input"):
            s.read(raw)
        self.assertEqual(s.receipt()["source_reads"],0)
        self.assertTrue(s.receipt()["failed"])
        self.assertEqual(s.receipt()["reference_output_tokens"],1)
        self.assertEqual(s.receipt()["reference_input_request_counts"],[10001])
        with self.assertRaises(TextSubmissionBlocked):s.read(raw)
        s=OfflineReadTranscript(b,"I_NATIVE",lambda t:1 if "shared" in t else OUTPUT_CAP+1)
        s.start()
        with self.assertRaisesRegex(TextSubmissionBlocked,"output cap"):
            s.read(raw)
        self.assertEqual(s.receipt()["source_reads"],0)
        self.assertEqual(s.receipt()["reference_output_tokens"],OUTPUT_CAP+1)
        s=OfflineReadTranscript(b,"D_MANAGED",lambda t:1)
        s.start()
        with self.assertRaises(TextSubmissionBlocked):
            s.read(b'{"filename":"full.xml","start":0,"start":1,"end":2}')
        self.assertTrue(s.receipt()["failed"])
        self.assertEqual(s.receipt()["reference_output_tokens"],1)
        s=OfflineReadTranscript(b,"D_FULL",lambda t:1)
        s.start()
        with self.assertRaises(TextSubmissionBlocked):s.submit(b"invalid")
        self.assertEqual(s.receipt()["reference_output_tokens"],1)
        self.assertFalse(s.receipt()["text_submission_finished"])
        s=OfflineReadTranscript(b,"D_FULL",lambda t:1)
        s.start()
        with self.assertRaises(ValueError):s.read(b"\xff")
        self.assertTrue(s.receipt()["unmeasurable_output"])


if __name__=="__main__":unittest.main()
