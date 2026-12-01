"""Offline transport admission and control binding tests."""
import json,unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from tools import reference_transport_isolated_controls as c
from tools import reference_transport_admission as a
from tools import reference_transport_factorial as f
from tools import exact_text_replacement_candidate as x
from src.runner.one_shot_text_transport import digest,TextSubmissionBlocked
from src.imperative_control.tool_policy import ImperativePreflightError

def sub(base,old,new,arm="D_FULL"):
    return json.dumps({"filename":"solution.py" if arm=="I_NATIVE" else "building.xml",
        "base_sha256":digest(base),"edits":[{"old":old,"new":new}]}).encode()

class AdmissionTests(unittest.TestCase):
    def test_pinned_control_binding(self):
        for case in f.cases():
            s=c.previous.control_script(case)
            c.bind(case["id"],s)
            with self.assertRaises(TextSubmissionBlocked):c.bind(case["id"],s+b"\n")
        with self.assertRaises(TextSubmissionBlocked):c.bind("foreign",b"")
    def test_native_original_receipt_and_one_attempt(self):
        raw=sub(b"","","import ifcopenshell\n","I_NATIVE")
        s=a.native_session("exact")
        rec=s.submit(raw)
        self.assertEqual(rec.submission_sha256,digest(raw))
        self.assertEqual(rec.final_bytes,b"import ifcopenshell\n")
        self.assertFalse(rec.receipt()["native_execution_authorized"])
        with self.assertRaises(TextSubmissionBlocked):s.submit(raw)
    def test_rejected_attempt_consumed(self):
        s=a.native_session("exact")
        with self.assertRaises(ImperativePreflightError):s.submit(sub(b"","","import os\n","I_NATIVE"))
        with self.assertRaises(TextSubmissionBlocked):s.submit(sub(b"","","import ifcopenshell\n","I_NATIVE"))
    def test_xml_validation_not_bypassed(self):
        with TemporaryDirectory() as t:
            source,b=f.prev.prepare(f.cases()[0],Path(t))
            doc=a.FactorialDocument("D_MANAGED",source,source_sha=b.source_sha,transport="exact")
            raw=sub(doc.base,"<Elements>","<Levels/><Elements>","D_MANAGED")
            with self.assertRaises(TextSubmissionBlocked):doc.submit(raw)
            with self.assertRaises(TextSubmissionBlocked):doc.submit(raw)
            dest=Path(t)/"result.ifc"
            with self.assertRaises(TextSubmissionBlocked):doc.compile_accepted(dest)
            self.assertFalse(dest.exists())
    def test_all_new_sources_both_admissions(self):
        with TemporaryDirectory() as t:
            for case in f.cases():
                script=c.previous.control_script(case);_,entry=c.bind(case["id"],script)
                folder=Path(t)/case["id"];folder.mkdir();source,b=f.prev.prepare(case,folder)
                for arm in f.own.ARMS:
                    final=script if arm=="I_NATIVE" else c.final_xml(case,arm,b.base(arm))
                    _,receipts=c.admit_pair(case,entry,source,b,arm,final)
                    self.assertEqual(receipts["line"]["final_sha256"],receipts["exact"]["final_sha256"])
                    self.assertNotEqual(receipts["line"]["submission_sha256"],receipts["exact"]["submission_sha256"])
if __name__=="__main__":unittest.main()
