import json,unittest
from tools import evaluate_external_bim_edit_smoke as e
class ExternalActual(unittest.TestCase):
    def test_frozen_report(self):
        raw=e.REPORT.read_bytes()
        self.assertEqual(e.digest(raw),"bc260e70e9592b72dc2c5998e0234beea29af9c0768cbf423e38c670273bc6ac")
        r=json.loads(raw)
        self.assertEqual(r["actual_generation_calls"],3)
        self.assertEqual(r["generated_python_executions"],0)
        self.assertEqual(r["retries"],0)
        self.assertEqual(r["cost"]["rounded_accounted_micro_usd"],94271)
        self.assertEqual(r["results"]["D_MANAGED"]["itt_score"],0.3865384223602182)
        for arm in ("I_NATIVE","D_FULL"):
            self.assertIsNone(r["results"][arm]["native_score"])
            self.assertEqual(r["results"][arm]["itt_score"],0)
        self.assertFalse(any(x["strict_itt"] for x in r["results"].values()))
        self.assertFalse(r["official_equivalence"])
if __name__=="__main__":unittest.main()
