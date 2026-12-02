"""Read-only manuscript evidence checks, no provider, no candidate runs."""
import json,unittest
from tools import synthesize_g3_paper_evidence as s
class PaperEvidence(unittest.TestCase):
    def test_reproducible(self):
        self.assertEqual(s.build(),json.loads(s.REPORT.read_bytes()))
    def test_denominators_and_bounds(self):
        q=s.build();a=q["accounting_only_not_pooled_effect"]
        self.assertEqual((a["attempts"],a["pass"],a["fail"],a["unresolved"]),(210,120,83,7))
        self.assertEqual(a["total_tokens"],13162133)
        self.assertEqual(a["accounted_estimate_usd"],"3.017052")
        v=q["studies"]
        self.assertEqual(len(v["own"]["per_task_four_condition_difference_bounds"]),12)
        self.assertAlmostEqual(v["own"]["managed_vs_python"]["strict_difference_bounds_managed_minus_python"][0],5/48)
        self.assertAlmostEqual(v["own"]["managed_vs_python"]["strict_difference_bounds_managed_minus_python"][1],8/48)
        self.assertAlmostEqual(v["v1"]["managed_vs_python"]["strict_difference_bounds_managed_minus_python"][0],-3/11)
        self.assertAlmostEqual(v["v1"]["managed_vs_python"]["strict_difference_bounds_managed_minus_python"][1],1/11)
        self.assertEqual(v["v2"]["managed_vs_python"]["strict_difference_bounds_managed_minus_python"],[0.0,0.0])
        self.assertLess(v["v2"]["managed_vs_python"]["mean_difference_bounds_managed_minus_python"][1],-.38)
    def test_no_claim_or_launch_drift(self):
        q=s.build()
        self.assertEqual(q["provider_calls_added"],0)
        self.assertFalse(q["external_new_candidate_gate"]["launch_allowed"])
        self.assertFalse(q["claims"]["external_generalization_validated"])
        self.assertFalse(q["claims"]["broad_accuracy_superiority_supported"])
        self.assertTrue(q["claims"]["output_token_advantage_in_all_three_studies"])
if __name__=="__main__":unittest.main()
