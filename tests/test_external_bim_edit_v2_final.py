"""Immutable V2 outcome and conservative classification checks. No execution."""
import unittest
from tools import evaluate_external_bim_edit_v2_native as n
class V2Final(unittest.TestCase):
    def test_pins_and_pairs(self):
        c=n.pinned(n.e.COLLECTION,n.COLLECTION_SHA)
        x=n.pinned(n.e.XML_REPORT,n.XML_SHA)
        r=n.pinned(n.NATIVE_REPORT,"a9cf1e2c0a53a0be96b8b437dd1b53f3b610aa187e4ecbcb5a44e1244d1073d8")
        s=n.pinned(n.SUMMARY,"9f8a961e5f92e7ed089c680ee58e010b2aa16b040bba5830d6266e1dd0342976")
        self.assertEqual(set(r["results"]),set(n.REVIEWED))
        self.assertEqual(r["reviewed_script_sha256"],n.REVIEWED)
        self.assertEqual(s["results"],x["results"]|r["results"])
        self.assertEqual(len(s["results"]),33)
        self.assertEqual(n.metrics(s["results"],c),s["v2_total"])
        self.assertEqual((s["v2_total"]["strict_pass"],s["v2_total"]["strict_fail"],s["v2_total"]["strict_unresolved"]),(4,29,0))
        for arm,passed,scored in (("D_MANAGED",2,3),("I_NATIVE",2,8),("D_FULL",0,1)):
            m=n.metrics({k:v for k,v in s["results"].items() if k.endswith("/"+arm)},c)
            self.assertEqual(m,s["by_arm"][arm]["v2"])
            self.assertEqual((m["strict_pass"],m["scored"]),(passed,scored))
        self.assertEqual(s["paired_strict_comparisons"]["D_MANAGED_vs_I_NATIVE"],{"a_only":1,"b_only":1,"tie_pass":1,"tie_fail":8})
        self.assertTrue(all(v["cleanup_confirmed"] for v in r["results"].values()))
        self.assertEqual(r["additional_provider_calls"],0)
        self.assertFalse(s["heldout"])
        n.e.old.verify_pins()
    def test_failure_classification(self):
        base={"events":["PRESTART_VERIFIED","CLEANUP_CONFIRMED"],"status":"ISOLATED_NONZERO_EXIT","capture":None}
        trace='Traceback (most recent call last):\n  File "/task/solution.py", line 12, in <module>\nAttributeError: x\n'
        self.assertEqual(n.classify_failure(base,trace),("PYTHON_CANDIDATE_EXCEPTION",False,0.0))
        self.assertEqual(n.classify_failure(base,"AttributeError: x"),("UNRESOLVED_ISOLATED_NONZERO_EXIT",None,None))
        self.assertEqual(n.classify_failure({**base,"events":[]},trace),("UNRESOLVED_WORKER",None,None))
        self.assertEqual(n.classify_failure({**base,"status":"WORKER_TIMEOUT"},""),("NATIVE_TIME_LIMIT",False,0.0))
if __name__=="__main__":unittest.main()
