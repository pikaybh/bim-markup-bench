"""Hash-pinned final report and actual-pair accounting regression tests."""
import copy
import json
import unittest
from pathlib import Path
from tools import analyze_reference_transport_actual as a
from src.runner.one_shot_text_transport import digest

class FinalActual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c,cls.e=a.load()
    def test_report_matches(self):
        r=a.analyze(self.c,self.e)
        raw=(json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
        self.assertEqual(a.REPORT.read_bytes(),raw)
        self.assertEqual((r["total"]["passed"],r["total"]["failed"],r["total"]["unresolved"]),(113,28,3))
        self.assertEqual([r["by_arm"][x]["passed"] for x in a.ARMS],[29,46,38])
        self.assertEqual(len(r["paired_comparisons"]["representation"]),12)
    def test_no_missing_attempt(self):
        e=copy.deepcopy(self.e);e["results"].pop(next(iter(e["results"])))
        with self.assertRaises(ValueError):a.analyze(self.c,e)
    def test_receipt_mismatch(self):
        e=copy.deepcopy(self.e);e["results"][next(iter(e["results"]))]["claim"]["response_sha256"]="0"*64
        with self.assertRaises(ValueError):a.analyze(self.c,e)
    def test_no_unknown_promotion(self):
        e=copy.deepcopy(self.e)
        v=next(x for x in e["results"].values() if x["result"]["itt_success"] is None)
        v["result"]["itt_success"]=True
        with self.assertRaises(ValueError):a.analyze(self.c,e)
    def test_external_control_is_not_model_score(self):
        path=a.ROOT/"reports/bim_edit_original_pilot_managed_native_control_20261201.json"
        raw=path.read_bytes()
        self.assertEqual(digest(raw),"7bedbb28eeb02b83ecf6839ae608434c91efb3a9c17743655ee8028895b3be86")
        r=json.loads(raw)
        self.assertEqual(r["model_calls"],0)
        self.assertFalse(r["official_equivalence"])
        self.assertEqual(r["scores"]["UNCHANGED_CONTROL"]["final_score"],0)
        self.assertEqual(r["scores"]["REFERENCE_SELF_CONTROL"]["final_score"],1)
        self.assertEqual(r["scores"]["D_MANAGED"]["final_score"],r["scores"]["I_NATIVE"]["final_score"])
        self.assertFalse(r["scores"]["D_MANAGED"]["strict_pass"])
