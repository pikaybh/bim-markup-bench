"""Check frozen failure diagnostics without executing candidates or contacting a provider."""
import json,unittest
from collections import Counter
from tools import diagnose_external_bim_edit_11 as d
from tools import diagnose_external_source_roundtrip as s
class FailureDiagnostic(unittest.TestCase):
    def test_pinned_evidence(self):
        d.verify_pins()
        self.assertEqual(d.digest(d.REPORT.read_bytes()),"e9651725bdfc27193c5293a88001b7f3ed2b989f532c9c532dca7f5b05bd8bf8")
        self.assertEqual(d.digest(s.REPORT.read_bytes()),"43bcb5560ec9ba6c61d1d800d7cf0e0e52c875c19a9dcaf6099efd7767204d68")
        r=json.loads(d.REPORT.read_bytes());v=json.loads(s.REPORT.read_bytes())
        prior=json.loads(d.f.EVALUATION.read_bytes())["results"]|json.loads(d.e.EVALUATION.read_bytes())["results"]
        self.assertEqual(set(prior),set(r["slots"]))
        self.assertEqual(len(prior),33)
        for slot,x in r["slots"].items():
            self.assertEqual(x["frozen_status"],prior[slot]["result"]["status"])
            self.assertEqual(x["frozen_strict_itt"],prior[slot]["result"]["strict_itt"])
        self.assertEqual(r["category_counts"],dict(Counter(x["category"] for x in r["slots"].values())))
        self.assertEqual(r["category_counts"]["PYTHON_API_OR_SIGNATURE_ERROR"],4)
        self.assertEqual(r["category_counts"]["UNSUPPORTED_OPERATION_OR_TYPE"],4)
        self.assertEqual(r["provider_calls"],0)
        self.assertFalse(r["first_attempt_scores_changed"])
        self.assertEqual((v["source_count"],v["source_native_validator_clean"],v["roundtrip_compiled"]),(9,0,0))
        counts=Counter()
        for src in v["sources"].values():
            self.assertGreater(src["native_source_finding_count"],0)
            self.assertEqual(src["roundtrip_status"],"REJECTED")
            for finding in src["native_source_validation_findings"]:
                counts[finding["attribute"]]+=finding["count"]
        self.assertEqual(dict(counts),{"LastModifyingApplication":19,"RelatedObjects":5,"IfcCurveBoundedPlane.InnerBoundaries":10})
        self.assertEqual(v["provider_calls"],0)
        self.assertFalse(v["target_data_read"])
if __name__=="__main__":unittest.main()
